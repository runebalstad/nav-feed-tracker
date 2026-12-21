"""Lager søknadse-poster for relevante stillinger og sender dem med Gmail.

Annonsene leses fra den lokale databasen (kolonnen `filterdata` har tittel og
annonsetekst fra feeden). Teksten skrives av Claude (CLAUDE_API_KEY i .env),
kladden lagres i mappen `soknader/`, og e-posten sendes fra GMAIL_USER med et
Gmail app-passord til SOKNAD_TIL. Mottaker er som standard deg selv – ingenting
går til arbeidsgiveren før du selv videresender kladden.

Bruk:
  python soknad.py                 # én søknad, nyeste usendte stilling først
  python soknad.py --antall 3      # tre stk
  python soknad.py --uuid <id>     # én bestemt stilling (også en som er sendt før)
  python soknad.py --lagre-kun     # bare lagre kladd, ingen e-post sendes
  python soknad.py --status        # vis alle søknader med status og oppfølgingsmerker
  python soknad.py --sett-status <uuid> intervju   # oppdater statusen

Valgfritt: legg din bakgrunn i `bakgrunn.txt`, så bruker Claude den i stedet
for å etterlate tomme plassholdere.
"""
import argparse
import json
import os
import smtplib
import ssl
import sqlite3
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path

import requests
from dotenv import load_dotenv

from main import DB_FIL, sett_opp_database

load_dotenv(override=True)

KLADDE_MAPPE = Path("soknader")
BAKGRUNN_FIL = Path("bakgrunn.txt")
ANTALL_ORD = (150, 250)
CLAUDE_URL = "https://api.anthropic.com/v1/messages"
GYLDIGE_STATUSER = ("kladd", "sendt", "intervju", "avslag")
OPPFOLGING_ETTER_DAGER = 14


def les_bakgrunn(fil=None):
    """Bakgrunnen din (utdanning, erfaring), eller tom streng hvis filen mangler."""
    fil = Path(fil) if fil else BAKGRUNN_FIL
    return fil.read_text(encoding="utf-8").strip() if fil.exists() else ""


def _beskrivelse(stilling):
    """Annonseteksten: feltet `beskrivelse`, eller ut av `filterdata` fra databasen."""
    if stilling.get("beskrivelse"):
        return stilling["beskrivelse"]
    try:
        return json.loads(stilling.get("filterdata") or "{}").get("description")
    except ValueError:
        return None


def lag_prompt(stilling, bakgrunn=""):
    """Bygger instruksen til Claude av annonsen og eventuell bakgrunn."""
    deler = [
        "Du skriver en søknadse-post på norsk (bokmål) til stillingen under. "
        "Skriv i første person, rettet til arbeidsgiveren.",
        "",
        f"Tittel: {stilling.get('tittel') or 'ikke oppgitt'}",
        f"Arbeidsgiver: {stilling.get('arbeidsgiver') or 'ikke oppgitt'}",
        f"Sted: {stilling.get('sted') or 'ikke oppgitt'}",
        f"Søknadsfrist: {stilling.get('soknadsfrist') or 'ikke oppgitt'}",
        "",
        "Annonsetekst:",
        (_beskrivelse(stilling) or "").strip()[:12000],
    ]
    if bakgrunn:
        deler += ["", "Min bakgrunn (bruk den der den passer, finn ikke på mer):", bakgrunn[:4000]]
    deler += [
        "",
        "Regler:",
        f"- {ANTALL_ORD[0]}–{ANTALL_ORD[1]} ord. Plain tekst, ingen markdown-symboler som ** eller #.",
        "- Bruk bare det som står i annonsen og i bakgrunnen. Ikke dikte erfaring, utdanning eller resultater.",
        "- Der noe personlig mangler, skriv en plassholder i klammer, f.eks. [beskriv relevant erfaring].",
        "- Avslutt med «Med vennlig hilsen» etterfulgt av [Fullt navn], [Telefon] og [E-post].",
        "- Ikke ta med emnelinje; svar bare med selve e-postteksten.",
    ]
    return "\n".join(deler)


def lag_soknadstekst(stilling, session=None, api_nokkel=None, modell=None, bakgrunn=""):
    """Ber Claude om søknadsteksten og returnerer den som plain tekst."""
    api_nokkel = api_nokkel or os.getenv("CLAUDE_API_KEY", "").strip()
    if not api_nokkel:
        raise SystemExit("Feil: CLAUDE_API_KEY mangler i .env.")
    modell = modell or os.getenv("CLAUDE_MODEL", "").strip() or "claude-sonnet-5-5"
    resp = (session or requests).post(
        CLAUDE_URL,
        headers={
            "x-api-key": api_nokkel,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": modell,
            "max_tokens": 1500,
            "messages": [{"role": "user", "content": lag_prompt(stilling, bakgrunn)}],
        },
        timeout=120,
    )
    resp.raise_for_status()
    blokker = resp.json().get("content") or []
    tekst = "\n".join(b.get("text", "") for b in blokker if b.get("type") == "text").strip()
    if not tekst:
        raise SystemExit("Feil: Claude svarte uten tekst.")
    return tekst


def rensk_emnelinje(tekst):
    """Fjerner en emnelinje modellen noen ganger skriver øverst, så den ikke dobles."""
    linjer = tekst.splitlines()
    if linjer and linjer[0].lstrip().startswith(("Emne:", "**Emne:", "*Emne:")):
        return "\n".join(linjer[1:]).lstrip()
    return tekst


def velg_stillinger(conn, uuid=None, antall=1):
    """Stillingene søknadene skal skrives for. Uten uuid: nyeste usendte først."""
    kolonner = "uuid, tittel, arbeidsgiver, sted, soknadsfrist, lenke, filterdata"
    if uuid:
        rad = conn.execute(f"SELECT {kolonner} FROM stillinger WHERE uuid = ?", (uuid,)).fetchone()
        if not rad:
            raise SystemExit(f"Feil: fant ingen lagret stilling med uuid {uuid}.")
        return [dict(zip(kolonner.split(", "), rad))]

    rader = conn.execute(
        f"SELECT {kolonner} FROM stillinger WHERE uuid NOT IN (SELECT uuid FROM soknader) "
        "ORDER BY publisert DESC LIMIT ?",
        (antall,),
    ).fetchall()
    return [dict(zip(kolonner.split(", "), rad)) for rad in rader]


def lagre_kladd(uuid, emne, tekst):
    """Lagrer kladden som plain tekst under soknader/ og returnerer filnavnet."""
    KLADDE_MAPPE.mkdir(exist_ok=True)
    dato = datetime.now().strftime("%Y-%m-%d")
    fil = KLADDE_MAPPE / f"{dato}-{uuid[:8]}.txt"
    fil.write_text(f"Emne: {emne}\n\n{tekst}\n", encoding="utf-8")
    return str(fil)


def send_epost(emne, tekst, til=None, fra=None, passord=None):
    """Sender med Gmail (app-passord, port 465). Returnerer mottakeren."""
    fra = (fra or os.getenv("GMAIL_USER", "")).strip()
    passord = (passord or os.getenv("GMAIL_APP_PASSWORD", "")).replace(" ", "").strip()
    til = (til or os.getenv("SOKNAD_TIL", "")).strip() or fra
    if not (fra and passord):
        raise SystemExit("Feil: GMAIL_USER / GMAIL_APP_PASSWORD mangler i .env (16-tegns app-passord).")
    msg = EmailMessage()
    msg["Subject"] = emne
    msg["From"] = fra
    msg["To"] = til
    msg.set_content(tekst)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context()) as server:
        server.login(fra, passord)
        server.send_message(msg)
    return til


def lag_soknader(conn, antall=1, uuid=None, lagre_kun=False, til=None):
    """Går gjennom stillingene, lager tekst, lagrer kladd og sender hvis ønsket."""
    stillinger = velg_stillinger(conn, uuid=uuid, antall=antall)
    if not stillinger:
        print("Ingen usendte relevante stillinger igjen – kjør python main.py for å synke nye.")
        return
    bakgrunn = les_bakgrunn()
    print(f"Lager {len(stillinger)} søknad{'er' if len(stillinger) > 1 else ''}"
          f"{' (lagrer bare kladd)' if lagre_kun else ''} …")

    for stilling in stillinger:
        emne = f"Søknad: {stilling['tittel']}"
        tekst = rensk_emnelinje(lag_soknadstekst(stilling, bakgrunn=bakgrunn))
        fil = lagre_kladd(stilling["uuid"], emne, tekst)
        print(f"Kladd lagret: {fil}")

        sendt_til = ""
        if not lagre_kun:
            try:
                sendt_til = send_epost(emne, tekst, til=til)
                print(f"Sendt til {sendt_til}.")
            except Exception as feil:
                print(f"E-post feilet (kladden er lagret): {feil}")

        conn.execute(
            "INSERT OR REPLACE INTO soknader (uuid, emne, fil, sendt_til, tidspunkt, status) VALUES (?, ?, ?, ?, ?, ?)",
            (stilling["uuid"], emne, fil, sendt_til, datetime.now().isoformat(timespec="seconds"), "sendt" if sendt_til else "kladd"),
        )
        conn.commit()


def vis_status(conn):
    """Viser alle søknader med status; sendte som har vært ute i over to uker merkes for oppfølging."""
    rader = conn.execute(
        "SELECT s.tidspunkt, s.status, COALESCE(st.tittel, s.emne), s.fil FROM soknader s "
        "LEFT JOIN stillinger st ON st.uuid = s.uuid ORDER BY s.tidspunkt DESC"
    ).fetchall()
    if not rader:
        print("Ingen søknader lagret ennå – kjør python soknad.py for å lage den første.")
        return
    grense = (datetime.now() - timedelta(days=OPPFOLGING_ETTER_DAGER)).isoformat(timespec="seconds")
    for tidspunkt, status, tittel, fil in rader:
        merk = f" – følg opp, ingen svar på over {OPPFOLGING_ETTER_DAGER} dager" if status == "sendt" and (tidspunkt or "") < grense else ""
        print(f"{tidspunkt}  [{status or 'kladd'}]  {tittel}")
        print(f"            {fil}{merk}")


def sett_status(conn, uuid, status):
    """Oppdaterer statusen på én søknad (kladd, sendt, intervju eller avslag)."""
    if status not in GYLDIGE_STATUSER:
        raise SystemExit(f"Feil: status må være én av: {', '.join(GYLDIGE_STATUSER)}.")
    if conn.execute("SELECT 1 FROM soknader WHERE uuid = ?", (uuid,)).fetchone() is None:
        raise SystemExit(f"Feil: fant ingen søknad med uuid {uuid}.")
    conn.execute("UPDATE soknader SET status = ? WHERE uuid = ?", (status, uuid))
    conn.commit()
    print(f"Status for {uuid[:8]} satt til '{status}'.")


def oppsett_database():
    """Gjenbruker hoveddatabasen og legger til søknadstabellen (med status) om den mangler."""
    conn = sett_opp_database()
    conn.execute(
        "CREATE TABLE IF NOT EXISTS soknader ("
        "uuid TEXT PRIMARY KEY, emne TEXT, fil TEXT, sendt_til TEXT, tidspunkt TEXT, status TEXT DEFAULT 'kladd')"
    )
    kolonner = {kol[1] for kol in conn.execute("PRAGMA table_info(soknader)")}
    if "status" not in kolonner:
        conn.execute("ALTER TABLE soknader ADD COLUMN status TEXT")
        # Gammel data: det som gikk ut med e-post er 'sendt', resten er 'kladd'.
        conn.execute("UPDATE soknader SET status = CASE WHEN sendt_til IS NOT NULL AND sendt_til != '' THEN 'sendt' ELSE 'kladd' END "
                     "WHERE status IS NULL OR status = ''")
    conn.commit()
    return conn


def les_argumenter():
    parser = argparse.ArgumentParser(description="Lager og sender søknadse-poster for lagrede stillinger.")
    parser.add_argument("--uuid", help="skriv søknad for én bestemt stilling (også en som er sendt før)")
    parser.add_argument("--antall", type=int, default=1, metavar="N", help="antall søknader per kjøring (1 som standard)")
    parser.add_argument("--lagre-kun", action="store_true", help="lagre kladder uten å sende e-post")
    parser.add_argument("--til", metavar="EP", help="mottaker (overstyrer SOKNAD_TIL; som standard deg selv)")
    parser.add_argument("--status", action="store_true", help="vis alle søknader med status og oppfølgingsmerker")
    parser.add_argument("--sett-status", nargs=2, metavar=("UUID", "STATUS"),
                        help=f"oppdater status på én søknad ({', '.join(GYLDIGE_STATUSER)})")
    return parser.parse_args()


if __name__ == "__main__":
    args = les_argumenter()
    db = oppsett_database()
    try:
        if args.status:
            vis_status(db)
        elif args.sett_status:
            sett_status(db, args.sett_status[0], args.sett_status[1])
        else:
            lag_soknader(db, antall=args.antall, uuid=args.uuid, lagre_kun=args.lagre_kun, til=args.til)
    finally:
        db.close()
