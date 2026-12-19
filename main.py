from collections import Counter
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
from email.utils import formatdate
import json
import os
import re
import sqlite3
import unicodedata
from urllib.parse import urljoin, urlparse

from dotenv import load_dotenv
import matplotlib.pyplot as plt
import requests
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter

from varsling import varsle
from teknologi import finn_teknologier

# override=True gjør at .env ved siden av skriptet styrer, selv om en gammel NAV_API_TOKEN
# ligger eksportert i shell-sesjonen (sånne stumme verdier ga 401 som var vanskelige å finne).
load_dotenv(override=True)

BASE_URL = "https://pam-stilling-feed.nav.no"
API_VERT = "pam-stilling-feed.nav.no"
DB_FIL, CSV_FIL, STYRK_FIL, FILTER_FIL = "minutvikling.db", "relevante_stillinger.csv", "styrk08.csv", "filter.json"
REMOTE_ORD_TITTEL = ("hjemmekontor", "remote", "fjernarbeid", "valgfri", "hvor som helst")
REMOTE_ORD_FULLTEKST = ("hjemmekontor", "remote", "fjernarbeid", "valgfri arbeidssted", "valgfritt arbeidssted", "hvor som helst i norge")
DB_KOLONNER = ["uuid", "tittel", "arbeidsgiver", "sted", "styrk08", "esco_kompetanser", "funnet_teknologi", "soknadsfrist", "publisert", "lenke"]


TEGN_KART = str.maketrans({"ø": "o", "æ": "a"})


def normaliser(tekst):
    """Små bokstaver uten tegnaksenter (ø→o, å→a), slik at 'Averøy' og 'averoy' sammenlignes likt."""
    tekst = unicodedata.normalize("NFKD", (tekst or "").lower())
    return "".join(t for t in tekst if not unicodedata.combining(t)).translate(TEGN_KART)


def trygg_url(url):
    """Følg bare feed-lenker som peker på Navs eget API-domene, så Bearer-tokenet aldri sendes til andre verter."""
    if not url:
        return None
    # Relative lenker løses mot BASE_URL og sjekkes på samme måte som absolutte, ellers kan
    # f.eks. "@annen.vert/x" eller "//annen.vert/x" lure tokenet over til en annen vert.
    fullstendig = urljoin(f"{BASE_URL}/", url)
    deler = urlparse(fullstendig)
    if deler.scheme != "https" or deler.netloc != API_VERT:
        print(f"Advarsel: hopper over ukjent lenke fra feeden ({deler.scheme}://{deler.netloc}).")
        return None
    return fullstendig


def eget_token():
    """Tokenet fra .env, eller tom streng hvis det mangler eller bare er plassholderen."""
    token = os.getenv("NAV_API_TOKEN", "").strip()
    if token.startswith("Bearer "):
        token = token[7:]
    return "" if token == "ditt_personlige_token_fra_nav" else token


def hent_api_token(session):
    token = eget_token()
    if token:
        if not token.startswith("eyJ"):
            print("Advarsel: NAV_API_TOKEN ser feil ut (et token skal starte med 'eyJ'). Sjekk at det er limt inn komplett i .env.")
        return token
    print("Advarsel: NAV_API_TOKEN mangler eller ser ugyldig ut i .env – henter offentlig test-token.")
    resp = session.get(f"{BASE_URL}/api/publicToken", timeout=10)
    resp.raise_for_status()
    jwt = [linje.strip() for linje in resp.text.splitlines() if linje.strip().startswith("eyJ")]
    return jwt[-1] if jwt else resp.text.strip()


def ny_session():
    retry = Retry(total=4, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504), allowed_methods=frozenset({"GET"}))
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def api_hent(session, url):
    """Hent med én mulighet til å fornye tokenet ved 401 (begrenset, så et ugyldig token ikke looper i evig tid).

    Bare det offentlige test-tokenet kan fornyes automatisk. Et personlig token fra .env kan ikke
    hentes på nytt herfra, så da stopper vi med en tydelig beskjed i stedet for å sende samme token igjen.
    """
    resp = session.get(url, timeout=60)
    if resp.status_code == 401:
        if eget_token():
            raise SystemExit("Feil: Nav avviste NAV_API_TOKEN (401). Tokenet er trolig utløpt – be Nav om et nytt og lim det inn i .env.")
        session.headers["Authorization"] = f"Bearer {hent_api_token(session)}"
        resp = session.get(url, timeout=60)
    return resp


def last_styrk_katalog():
    if not os.path.exists(STYRK_FIL):
        return {}
    with open(STYRK_FIL, mode="r", encoding="utf-8-sig") as f:
        return {(r.get("code") or "").strip(): (r.get("name") or "").strip() for r in csv.DictReader(f) if r.get("code")}


def sett_opp_database():
    conn = sqlite3.connect(DB_FIL)
    conn.execute("CREATE TABLE IF NOT EXISTS stillinger (uuid TEXT PRIMARY KEY, tittel TEXT, arbeidsgiver TEXT, sted TEXT, styrk08 TEXT, esco_kompetanser TEXT, funnet_teknologi TEXT, soknadsfrist TEXT, publisert TEXT, lenke TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS tilstand (id INTEGER PRIMARY KEY CHECK (id = 1), neste_url TEXT)")
    kolonner = {kol[1] for kol in conn.execute("PRAGMA table_info(stillinger)")}
    # filterdata: feltene matcher_kriterier trenger, så lagrede annonser kan sjekkes på nytt når filter.json endres.
    if "filterdata" not in kolonner:
        conn.execute("ALTER TABLE stillinger ADD COLUMN filterdata TEXT")
    if "funnet_teknologi" not in kolonner:
        conn.execute("ALTER TABLE stillinger ADD COLUMN funnet_teknologi TEXT")
        # Fyll inn teknologier for annonser lagret før kolonnen fantes – teksten ligger i filterdata.
        for uuid, filterdata in conn.execute("SELECT uuid, filterdata FROM stillinger").fetchall():
            try:
                ad = json.loads(filterdata) if filterdata else None
            except ValueError:
                ad = None
            if ad:
                tech = json.dumps(finn_teknologier(ad.get("title"), ad.get("description")), ensure_ascii=False)
                conn.execute("UPDATE stillinger SET funnet_teknologi = ? WHERE uuid = ?", (tech, uuid))
    conn.commit()
    return conn


def er_aktuell_for_nedlasting(entry, konfig):
    steder = [normaliser(s) for s in (konfig.get("steder") or [])]
    if not steder:
        return True
    kommune = normaliser(entry.get("municipal"))
    tittel = normaliser(entry.get("title"))
    if konfig.get("inkluder_hjemmekontor", True) and any(w in tittel for w in REMOTE_ORD_TITTEL):
        return True
    tillatte_kommuner = {normaliser(k) for k in (konfig.get("forhandsfilter_kommuner") or [])}
    return (not kommune) or any(s in kommune for s in steder) or (kommune in tillatte_kommuner)


def er_egen_ord(ord_, tekst):
    """Sann når ordet står som et eget ord, så 'api' ikke treffer 'apiary'."""
    return re.search(rf"(?<![a-z0-9]){re.escape(normaliser(ord_))}(?![a-z0-9])", tekst) is not None


def matcher_kriterier(ad, konfig):
    styrk_koder = konfig.get("styrk_koder")
    if styrk_koder:
        annonse_styrk = [c.get("code") or "" for c in (ad.get("categoryList") or []) if c.get("categoryType") == "STYRK08"]
        if not any(kode.startswith(s) for kode in annonse_styrk for s in styrk_koder):
            return False

    steder = konfig.get("steder")
    fulltekst = normaliser(f"{ad.get('title', '')} {ad.get('description', '')}")
    if steder:
        lok_tekst = normaliser(" ".join(f"{l.get('city', '')} {l.get('municipal', '')} {l.get('county', '')}" for l in (ad.get("workLocations") or [])))
        treff_sted = any(normaliser(sted) in lok_tekst for sted in steder)
        treff_remote = konfig.get("inkluder_hjemmekontor", True) and any(w in fulltekst for w in REMOTE_ORD_FULLTEKST)
        if not (treff_sted or treff_remote):
            return False

    nokkelord = konfig.get("nokkelord")
    return (not nokkelord) or any(er_egen_ord(w, fulltekst) for w in nokkelord)


def synkroniser_og_filtrer(maks_sider=None, dager_tilbake_ved_start=None):
    with open(FILTER_FIL, mode="r", encoding="utf-8") as f:
        konfig = json.load(f)
    styrk_katalog = last_styrk_katalog()
    conn = sett_opp_database()
    try:
        session = ny_session()
        session.headers.update({"Authorization": f"Bearer {hent_api_token(session)}", "Accept": "application/json"})

        rad = conn.execute("SELECT neste_url FROM tilstand WHERE id = 1").fetchone()
        forste_kjoring = not (rad and rad[0])
        if rad and rad[0]:
            neste_url = rad[0]
        elif dager_tilbake_ved_start:
            # Første gang med hurtigoppstart: hent alle endringer siden datoen – da må vi starte
            # på første side av endringene (?last=true gir bare selve sluttsiden).
            neste_url = f"{BASE_URL}/api/v1/feed"
            # formatdate gir RFC-1123 på GMT uavhengig av systemlokalen; strftime med %a/%b
            # gir norske dags- og månedsnavn som Navs API avviser.
            start = datetime.now(timezone.utc) - timedelta(days=dager_tilbake_ved_start)
            session.headers["If-Modified-Since"] = formatdate(start.timestamp(), usegmt=True)
        else:
            neste_url = f"{BASE_URL}/api/v1/feed?last=true"

        sider, treff, fjernet, hoppet = 0, 0, 0, 0
        nye_uuider = []
        print(f"Synkroniserer fra: {neste_url}")

        while neste_url and (maks_sider is None or sider < maks_sider):
            resp = api_hent(session, neste_url)
            session.headers.pop("If-Modified-Since", None)
            if resp.status_code == 304:
                break
            resp.raise_for_status()
            data = resp.json()
            sider += 1
            treff_side = 0

            c = conn.cursor()
            for item in (data.get("items") or []):
                entry = item.get("_feed_entry") or {}
                uuid = entry.get("uuid") or item.get("id")
                if not uuid:
                    continue
                status = entry.get("status")
                if not status:
                    # Uten status vet vi ikke om annonsen er stengt – la den lagrede raden stå.
                    continue
                if status != "ACTIVE":
                    c.execute("DELETE FROM stillinger WHERE uuid = ?", (uuid,))
                    fjernet += c.rowcount
                    continue
                if not er_aktuell_for_nedlasting(entry, konfig):
                    hoppet += 1
                    continue

                ad_path = trygg_url(item.get("url"))
                if not ad_path:
                    continue
                ad_resp = api_hent(session, ad_path)
                if ad_resp.status_code == 404:
                    continue
                ad_resp.raise_for_status()
                ad = ad_resp.json().get("ad_content") or {}

                if matcher_kriterier(ad, konfig):
                    c.execute("SELECT 1 FROM stillinger WHERE uuid = ?", (uuid,))
                    er_ny = c.fetchone() is None
                    arbeidsgiver = (ad.get("employer") or {}).get("name") or "Ukjent"
                    sted_str = ", ".join(filter(None, [l.get("municipal") or l.get("city") for l in (ad.get("workLocations") or [])]))
                    styrk_str = ", ".join(filter(None, (cat.get("code") for cat in (ad.get("categoryList") or []) if cat.get("categoryType") == "STYRK08")))
                    esco = list(dict.fromkeys([cat.get("name").strip() for cat in (ad.get("categoryList") or []) if "ESCO" in (cat.get("categoryType") or "").upper() and cat.get("name")]))
                    teknologier = finn_teknologier(ad.get("title"), ad.get("description"))
                    lenke = f"https://arbeidsplassen.nav.no/stillinger/stilling/{uuid}"
                    filterdata = json.dumps({
                        "title": ad.get("title"),
                        "description": ad.get("description"),
                        "categoryList": [cat for cat in (ad.get("categoryList") or []) if cat.get("categoryType") == "STYRK08"],
                        "workLocations": [{k: l.get(k) for k in ("city", "municipal", "county")} for l in (ad.get("workLocations") or [])],
                    }, ensure_ascii=False)
                    c.execute(f"INSERT OR REPLACE INTO stillinger ({', '.join(DB_KOLONNER)}, filterdata) VALUES ({', '.join('?' * (len(DB_KOLONNER) + 1))})",
                              (uuid, ad.get("title"), arbeidsgiver, sted_str, styrk_str, json.dumps(esco, ensure_ascii=False), json.dumps(teknologier, ensure_ascii=False), ad.get("applicationDue"), ad.get("published"), lenke, filterdata))
                    treff_side += 1
                    if er_ny:
                        nye_uuider.append(uuid)

            conn.commit()
            treff += treff_side
            print(f"Side {sider}: +{treff_side} treff (hoppet over {hoppet} utenfor fylke hittil)...")
            next_path = data.get("next_url")
            if not next_path:
                # Vi er på slutten av feeden. Lagre denne sidens id som bokmerke, slik at neste
                # kjøring spør samme side på nytt og følger eventuelle nye sider som da dukker opp.
                sidens_id = data.get("id")
                if sidens_id:
                    conn.execute("INSERT OR REPLACE INTO tilstand (id, neste_url) VALUES (1, ?)", (f"{BASE_URL}/api/v1/feed/{sidens_id}",))
                    conn.commit()
                break
            neste_url = trygg_url(next_path)
            if not neste_url:
                break
            conn.execute("INSERT OR REPLACE INTO tilstand (id, neste_url) VALUES (1, ?)", (neste_url,))
            conn.commit()

        print(f"Ferdig! Leste {sider} sider (+{treff} treff, -{fjernet} fjernet).")
        eksporter_og_visualiser(conn, styrk_katalog, konfig)
        # Ved hurtigoppstart er alle treff «nye» – da varsles det ikke.
        if nye_uuider and not forste_kjoring:
            varsle(conn, nye_uuider)
    finally:
        conn.close()


ISO_DATO = re.compile(r"^(\d{4}-\d{2}-\d{2})")


def er_utlopt(soknadsfrist, idag=None):
    """Sann bare når fristen starter med en gyldig ISO-dato før i dag. Fritekst ('15. januar 2027', 'Snarest') får stå."""
    treff = ISO_DATO.match((soknadsfrist or "").strip())
    if not treff:
        return False
    try:
        frist = date.fromisoformat(treff.group(1))
    except ValueError:
        return False
    return frist < (idag or date.today())


def fjern_utloppte(conn):
    utlopte = [(uuid,) for uuid, frist in conn.execute("SELECT uuid, soknadsfrist FROM stillinger") if er_utlopt(frist)]
    conn.executemany("DELETE FROM stillinger WHERE uuid = ?", utlopte)
    if utlopte:
        print(f"Slettet {len(utlopte)} annonser med utgått søknadsfrist.")
    conn.commit()


def fjern_uaktuelle(conn, konfig):
    """Slett lagrede annonser som ikke lenger passer filter.json (f.eks. etter at en STYRK-kode er fjernet).

    Rader lagret før filterdata-kolonnen fantes har bare STYRK-kodene sine, så de sjekkes kun mot styrk_koder.
    """
    bare_styrk = {"styrk_koder": konfig.get("styrk_koder")}
    uaktuelle = []
    for uuid, styrk, filterdata in conn.execute("SELECT uuid, styrk08, filterdata FROM stillinger"):
        try:
            ad = json.loads(filterdata) if filterdata else None
        except ValueError:
            ad = None
        if ad is not None:
            passer = matcher_kriterier(ad, konfig)
        else:
            koder = [k.strip() for k in (styrk or "").split(",") if k.strip()]
            passer = matcher_kriterier({"categoryList": [{"categoryType": "STYRK08", "code": k} for k in koder]}, bare_styrk)
        if not passer:
            uaktuelle.append((uuid,))
    conn.executemany("DELETE FROM stillinger WHERE uuid = ?", uaktuelle)
    if uaktuelle:
        print(f"Slettet {len(uaktuelle)} annonser som ikke lenger passer filter.json.")
    conn.commit()


def excel_hyperlenke(url, visningstekst):
    """Excel-/LibreOffice-formel som gjør lenken klikkbar når CSV-en åpnes i et regneark."""
    if not url:
        return ""
    trygg = url.replace('"', '""')
    return f'=HYPERLINK("{trygg}"; "{visningstekst}")'


def trygg_csv_verdi(verdi):
    if isinstance(verdi, str) and verdi.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + verdi
    return verdi


def lag_graf(teller, antall_stillinger, filnavn, tittel, topp_n=12):
    topp = teller.most_common(topp_n)[::-1]
    plt.figure(figsize=(10, 6))
    plt.barh([x[0] for x in topp], [(x[1] / antall_stillinger) * 100 for x in topp], color="#0067c5")
    plt.xlabel("Andel av relevante stillinger (%)")
    plt.title(f"{tittel} ({antall_stillinger} stillinger)")
    plt.tight_layout()
    plt.savefig(filnavn, dpi=150)
    plt.close()


def eksporter_og_visualiser(conn, styrk_katalog, konfig, topp_n=12):
    fjern_utloppte(conn)
    fjern_uaktuelle(conn, konfig)
    rader = [dict(zip(DB_KOLONNER, rad)) for rad in conn.execute(f"SELECT {', '.join(DB_KOLONNER)} FROM stillinger ORDER BY publisert DESC")]
    esco_teller, tech_teller = Counter(), Counter()
    with open(CSV_FIL, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(DB_KOLONNER + ["yrkesnavn_styrk08"])
        for rad in rader:
            koder = [k.strip() for k in (rad["styrk08"] or "").split(",") if k.strip()]
            try:
                esco = json.loads(rad["esco_kompetanser"] or "[]")
            except ValueError:
                esco = []
            try:
                teknologier = json.loads(rad["funnet_teknologi"] or "[]")
            except ValueError:
                teknologier = []
            for tag in esco:
                esco_teller[tag] += 1
            for t in teknologier:
                tech_teller[t] += 1
            rad_liste = [rad[kolonne] for kolonne in DB_KOLONNER]
            rad_liste[5] = ", ".join(esco)
            rad_liste[6] = ", ".join(teknologier)
            rad_liste[9] = excel_hyperlenke(rad_liste[9], "Vis annonse")
            rad_liste.append(", ".join(styrk_katalog.get(k, k) for k in koder))
            writer.writerow([verdi if indeks == 9 else trygg_csv_verdi(verdi)
                             for indeks, verdi in enumerate(rad_liste)])
    print(f"Eksporterte {len(rader)} aktive stillinger til '{CSV_FIL}'.")

    if esco_teller and rader:
        lag_graf(esco_teller, len(rader), "topp_kompetanser.png", f"Topp {min(topp_n, len(esco_teller))} etterspurte ESCO-kompetanser", topp_n)
        print("Lagret graf til 'topp_kompetanser.png'.")
    if tech_teller and rader:
        lag_graf(tech_teller, len(rader), "topp_teknologier.png", f"Topp {min(topp_n, len(tech_teller))} etterspurte teknologier", topp_n)
        print("Lagret graf til 'topp_teknologier.png'.")


def les_argumenter():
    parser = argparse.ArgumentParser(description="Synkroniser Navs stillingsfeed og lag kompetansegraf.")
    parser.add_argument("--alle-sider", action="store_true", help="les hele feeden, ikke bare de første sidene")
    parser.add_argument("--maks-sider", type=int, default=15, help="øvre grense for antall feedsider per kjøring (15 som standard)")
    parser.add_argument("--dager-tilbake", type=int, metavar="N", help="ved første kjøring: hent bare endringer fra de siste N dagene")
    return parser.parse_args()


if __name__ == "__main__":
    args = les_argumenter()
    synkroniser_og_filtrer(maks_sider=None if args.alle_sider else args.maks_sider, dager_tilbake_ved_start=args.dager_tilbake)
