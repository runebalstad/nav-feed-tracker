"""Interaktiv meny for å endre filter.json.

Søker yrker mot styrk08.csv og lar fylkesvalget bestemme kommunene i
forhandsfilteret, så listen ikke må vedlikeholdes for hånd.
"""
import json

from main import FILTER_FIL, last_styrk_katalog, normaliser


KOMMUNER_ETTER_FYLKE = {
    "Oslo": {
        "Oslo": ["Oslo"]
    },
    "Rogaland": {
        "Bjerkreim": ["Bjerkreim"],
        "Bokn": ["Bokn"],
        "Eigersund": ["Eigersund"],
        "Gjesdal": ["Gjesdal"],
        "Haugesund": ["Haugesund"],
        "Hjelmeland": ["Hjelmeland"],
        "Hå": ["Hå"],
        "Karmøy": ["Karmøy"],
        "Klepp": ["Klepp"],
        "Kvitsøy": ["Kvitsøy"],
        "Lund": ["Lund"],
        "Randaberg": ["Randaberg"],
        "Sandnes": ["Sandnes"],
        "Sauda": ["Sauda"],
        "Sokndal": ["Sokndal"],
        "Sola": ["Sola"],
        "Stavanger": ["Stavanger"],
        "Strand": ["Strand"],
        "Suldal": ["Suldal"],
        "Time": ["Time"],
        "Tysvær": ["Tysvær"],
        "Utsira": ["Utsira"],
        "Vindafjord": ["Vindafjord"]
    },
    "Møre og Romsdal": {
        "Aukra": ["Aukra"],
        "Aure": ["Aure"],
        "Averøy": ["Averøy"],
        "Fjord": ["Fjord"],
        "Giske": ["Giske"],
        "Gjemnes": ["Gjemnes"],
        "Haram": ["Haram"],
        "Hareid": ["Hareid"],
        "Herøy (Møre og Romsdal)": ["Herøy (Møre og Romsdal)", "Herøy"],
        "Hustadvika": ["Hustadvika"],
        "Kristiansund": ["Kristiansund"],
        "Molde": ["Molde"],
        "Rauma": ["Rauma"],
        "Sande": ["Sande"],
        "Smøla": ["Smøla"],
        "Stranda": ["Stranda"],
        "Sula": ["Sula"],
        "Sunndal": ["Sunndal"],
        "Surnadal": ["Surnadal"],
        "Sykkylven": ["Sykkylven"],
        "Tingvoll": ["Tingvoll"],
        "Ulstein": ["Ulstein"],
        "Vanylven": ["Vanylven"],
        "Vestnes": ["Vestnes"],
        "Volda": ["Volda"],
        "Ålesund": ["Ålesund"],
        "Ørsta": ["Ørsta"]
    },
    "Nordland": {
        "Alstahaug": ["Alstahaug"],
        "Andøy": ["Andøy"],
        "Beiarn": ["Beiarn"],
        "Bindal": ["Bindal"],
        "Bodø": ["Bodø"],
        "Brønnøy": ["Brønnøy"],
        "Bø": ["Bø"],
        "Dønna": ["Dønna"],
        "Evenes": ["Evenes - Evenášši", "Evenes", "Evenášši"],
        "Fauske": ["Fauske - Fuossko", "Fauske", "Fuossko"],
        "Flakstad": ["Flakstad"],
        "Gildeskål": ["Gildeskål"],
        "Grane": ["Grane"],
        "Hadsel": ["Hadsel"],
        "Hamarøy": ["Hábmer - Hamarøy", "Hábmer", "Hamarøy"],
        "Hattfjelldal": ["Aarborte - Hattfjelldal", "Aarborte", "Hattfjelldal"],
        "Hemnes": ["Hemnes"],
        "Herøy (Nordland)": ["Herøy (Nordland)", "Herøy"],
        "Leirfjord": ["Leirfjord"],
        "Lurøy": ["Lurøy"],
        "Lødingen": ["Lødingen"],
        "Meløy": ["Meløy"],
        "Moskenes": ["Moskenes"],
        "Narvik": ["Narvik"],
        "Nesna": ["Nesna"],
        "Rana": ["Rana - Raane", "Rana", "Raane"],
        "Rødøy": ["Rødøy"],
        "Røst": ["Røst"],
        "Saltdal": ["Saltdal"],
        "Sortland": ["Sortland - Suortá", "Sortland", "Suortá"],
        "Steigen": ["Steigen"],
        "Sømna": ["Sømna"],
        "Sørfold": ["Sørfold - Fuolldá", "Sørfold", "Fuolldá"],
        "Træna": ["Træna"],
        "Vefsn": ["Vefsn"],
        "Vega": ["Vega"],
        "Vestvågøy": ["Vestvågøy"],
        "Vevelstad": ["Vevelstad"],
        "Vågan": ["Vågan"],
        "Værøy": ["Værøy"],
        "Øksnes": ["Øksnes"]
    },
    "Østfold": {
        "Aremark": ["Aremark"],
        "Fredrikstad": ["Fredrikstad"],
        "Halden": ["Halden"],
        "Hvaler": ["Hvaler"],
        "Indre Østfold": ["Indre Østfold"],
        "Marker": ["Marker"],
        "Moss": ["Moss"],
        "Rakkestad": ["Rakkestad"],
        "Råde": ["Råde"],
        "Sarpsborg": ["Sarpsborg"],
        "Skiptvet": ["Skiptvet"],
        "Våler (Østfold)": ["Våler (Østfold)", "Våler"]
    },
    "Akershus": {
        "Asker": ["Asker"],
        "Aurskog-Høland": ["Aurskog-Høland"],
        "Bærum": ["Bærum"],
        "Eidsvoll": ["Eidsvoll"],
        "Enebakk": ["Enebakk"],
        "Frogn": ["Frogn"],
        "Gjerdrum": ["Gjerdrum"],
        "Hurdal": ["Hurdal"],
        "Jevnaker": ["Jevnaker"],
        "Lillestrøm": ["Lillestrøm"],
        "Lunner": ["Lunner"],
        "Lørenskog": ["Lørenskog"],
        "Nannestad": ["Nannestad"],
        "Nes": ["Nes"],
        "Nesodden": ["Nesodden"],
        "Nittedal": ["Nittedal"],
        "Nordre Follo": ["Nordre Follo"],
        "Rælingen": ["Rælingen"],
        "Ullensaker": ["Ullensaker"],
        "Vestby": ["Vestby"],
        "Ås": ["Ås"]
    },
    "Buskerud": {
        "Drammen": ["Drammen"],
        "Flesberg": ["Flesberg"],
        "Flå": ["Flå"],
        "Gol": ["Gol"],
        "Hemsedal": ["Hemsedal"],
        "Hol": ["Hol"],
        "Hole": ["Hole"],
        "Kongsberg": ["Kongsberg"],
        "Krødsherad": ["Krødsherad"],
        "Lier": ["Lier"],
        "Modum": ["Modum"],
        "Nesbyen": ["Nesbyen"],
        "Nore og Uvdal": ["Nore og Uvdal"],
        "Ringerike": ["Ringerike"],
        "Rollag": ["Rollag"],
        "Sigdal": ["Sigdal"],
        "Ål": ["Ål"],
        "Øvre Eiker": ["Øvre Eiker"]
    },
    "Innlandet": {
        "Alvdal": ["Alvdal"],
        "Dovre": ["Dovre"],
        "Eidskog": ["Eidskog"],
        "Elverum": ["Elverum"],
        "Engerdal": ["Engerdal"],
        "Etnedal": ["Etnedal"],
        "Folldal": ["Folldal"],
        "Gausdal": ["Gausdal"],
        "Gjøvik": ["Gjøvik"],
        "Gran": ["Gran"],
        "Grue": ["Grue"],
        "Hamar": ["Hamar"],
        "Kongsvinger": ["Kongsvinger"],
        "Lesja": ["Lesja"],
        "Lillehammer": ["Lillehammer"],
        "Lom": ["Lom"],
        "Løten": ["Løten"],
        "Nord-Aurdal": ["Nord-Aurdal"],
        "Nord-Fron": ["Nord-Fron"],
        "Nord-Odal": ["Nord-Odal"],
        "Nordre Land": ["Nordre Land"],
        "Os": ["Os"],
        "Rendalen": ["Rendalen"],
        "Ringebu": ["Ringebu"],
        "Ringsaker": ["Ringsaker"],
        "Sel": ["Sel"],
        "Skjåk": ["Skjåk"],
        "Stange": ["Stange"],
        "Stor-Elvdal": ["Stor-Elvdal"],
        "Søndre Land": ["Søndre Land"],
        "Sør-Aurdal": ["Sør-Aurdal"],
        "Sør-Fron": ["Sør-Fron"],
        "Sør-Odal": ["Sør-Odal"],
        "Tolga": ["Tolga"],
        "Trysil": ["Trysil"],
        "Tynset": ["Tynset"],
        "Vang": ["Vang"],
        "Vestre Slidre": ["Vestre Slidre"],
        "Vestre Toten": ["Vestre Toten"],
        "Vågå": ["Vågå"],
        "Våler (Innlandet)": ["Våler (Innlandet)", "Våler"],
        "Åmot": ["Åmot"],
        "Åsnes": ["Åsnes"],
        "Østre Toten": ["Østre Toten"],
        "Øyer": ["Øyer"],
        "Øystre Slidre": ["Øystre Slidre"]
    },
    "Vestfold": {
        "Færder": ["Færder"],
        "Holmestrand": ["Holmestrand"],
        "Horten": ["Horten"],
        "Larvik": ["Larvik"],
        "Sandefjord": ["Sandefjord"],
        "Tønsberg": ["Tønsberg"]
    },
    "Telemark": {
        "Bamble": ["Bamble"],
        "Drangedal": ["Drangedal"],
        "Fyresdal": ["Fyresdal"],
        "Hjartdal": ["Hjartdal"],
        "Kragerø": ["Kragerø"],
        "Kviteseid": ["Kviteseid"],
        "Midt-Telemark": ["Midt-Telemark"],
        "Nissedal": ["Nissedal"],
        "Nome": ["Nome"],
        "Notodden": ["Notodden"],
        "Porsgrunn": ["Porsgrunn"],
        "Seljord": ["Seljord"],
        "Siljan": ["Siljan"],
        "Skien": ["Skien"],
        "Tinn": ["Tinn"],
        "Tokke": ["Tokke"],
        "Vinje": ["Vinje"]
    },
    "Agder": {
        "Arendal": ["Arendal"],
        "Birkenes": ["Birkenes"],
        "Bygland": ["Bygland"],
        "Bykle": ["Bykle"],
        "Evje og Hornnes": ["Evje og Hornnes"],
        "Farsund": ["Farsund"],
        "Flekkefjord": ["Flekkefjord"],
        "Froland": ["Froland"],
        "Gjerstad": ["Gjerstad"],
        "Grimstad": ["Grimstad"],
        "Hægebostad": ["Hægebostad"],
        "Iveland": ["Iveland"],
        "Kristiansand": ["Kristiansand"],
        "Kvinesdal": ["Kvinesdal"],
        "Lillesand": ["Lillesand"],
        "Lindesnes": ["Lindesnes"],
        "Lyngdal": ["Lyngdal"],
        "Risør": ["Risør"],
        "Sirdal": ["Sirdal"],
        "Tvedestrand": ["Tvedestrand"],
        "Valle": ["Valle"],
        "Vegårshei": ["Vegårshei"],
        "Vennesla": ["Vennesla"],
        "Åmli": ["Åmli"],
        "Åseral": ["Åseral"]
    },
    "Vestland": {
        "Alver": ["Alver"],
        "Askvoll": ["Askvoll"],
        "Askøy": ["Askøy"],
        "Aurland": ["Aurland"],
        "Austevoll": ["Austevoll"],
        "Austrheim": ["Austrheim"],
        "Bergen": ["Bergen"],
        "Bjørnafjorden": ["Bjørnafjorden"],
        "Bremanger": ["Bremanger"],
        "Bømlo": ["Bømlo"],
        "Eidfjord": ["Eidfjord"],
        "Etne": ["Etne"],
        "Fedje": ["Fedje"],
        "Fitjar": ["Fitjar"],
        "Fjaler": ["Fjaler"],
        "Gloppen": ["Gloppen"],
        "Gulen": ["Gulen"],
        "Hyllestad": ["Hyllestad"],
        "Høyanger": ["Høyanger"],
        "Kinn": ["Kinn"],
        "Kvam": ["Kvam"],
        "Kvinnherad": ["Kvinnherad"],
        "Luster": ["Luster"],
        "Lærdal": ["Lærdal"],
        "Masfjorden": ["Masfjorden"],
        "Modalen": ["Modalen"],
        "Osterøy": ["Osterøy"],
        "Samnanger": ["Samnanger"],
        "Sogndal": ["Sogndal"],
        "Solund": ["Solund"],
        "Stad": ["Stad"],
        "Stord": ["Stord"],
        "Stryn": ["Stryn"],
        "Sunnfjord": ["Sunnfjord"],
        "Sveio": ["Sveio"],
        "Tysnes": ["Tysnes"],
        "Ullensvang": ["Ullensvang"],
        "Ulvik": ["Ulvik"],
        "Vaksdal": ["Vaksdal"],
        "Vik": ["Vik"],
        "Voss": ["Voss"],
        "Årdal": ["Årdal"],
        "Øygarden": ["Øygarden"]
    },
    "Trøndelag": {
        "Flatanger": ["Flatanger"],
        "Frosta": ["Frosta"],
        "Frøya": ["Frøya"],
        "Grong": ["Grong"],
        "Heim": ["Heim"],
        "Hitra": ["Hitra"],
        "Holtålen": ["Holtålen"],
        "Høylandet": ["Høylandet"],
        "Inderøy": ["Inderøy"],
        "Indre Fosen": ["Indre Fosen"],
        "Leka": ["Leka"],
        "Levanger": ["Levanger - Levangke", "Levanger", "Levangke"],
        "Lierne": ["Lierne"],
        "Malvik": ["Malvik"],
        "Melhus": ["Melhus"],
        "Meråker": ["Meråker"],
        "Midtre Gauldal": ["Midtre Gauldal"],
        "Namsos": ["Namsos - Nåavmesjenjaelmie", "Namsos", "Nåavmesjenjaelmie"],
        "Namsskogan": ["Namsskogan"],
        "Nærøysund": ["Nærøysund"],
        "Oppdal": ["Oppdal"],
        "Orkland": ["Orkland"],
        "Osen": ["Osen"],
        "Overhalla": ["Overhalla"],
        "Rennebu": ["Rennebu"],
        "Rindal": ["Rindal"],
        "Røros": ["Røros - Rosse", "Røros", "Rosse"],
        "Røyrvik": ["Raarvihke - Røyrvik", "Raarvihke", "Røyrvik"],
        "Selbu": ["Selbu"],
        "Skaun": ["Skaun"],
        "Snåsa": ["Snåase - Snåsa", "Snåase", "Snåsa"],
        "Steinkjer": ["Steinkjer"],
        "Stjørdal": ["Stjørdal"],
        "Trondheim": ["Trondheim - Tråante", "Trondheim", "Tråante"],
        "Tydal": ["Tydal"],
        "Verdal": ["Verdal"],
        "Åfjord": ["Åfjord"],
        "Ørland": ["Ørland"]
    },
    "Troms": {
        "Balsfjord": ["Balsfjord"],
        "Bardu": ["Bardu"],
        "Dyrøy": ["Dyrøy"],
        "Gratangen": ["Gratangen - Rivtták", "Gratangen", "Rivtták"],
        "Harstad": ["Harstad - Hárstták", "Harstad", "Hárstták"],
        "Ibestad": ["Ibestad"],
        "Karlsøy": ["Karlsøy"],
        "Kvæfjord": ["Kvæfjord"],
        "Kvænangen": ["Kvænangen"],
        "Kåfjord": ["Gáivuotna - Kåfjord - Kaivuono", "Gáivuotna", "Kåfjord", "Kaivuono"],
        "Lavangen": ["Loabák - Lavangen", "Loabák", "Lavangen"],
        "Lyngen": ["Lyngen"],
        "Målselv": ["Målselv"],
        "Nordreisa": ["Nordreisa - Ráisa - Raisi", "Nordreisa", "Ráisa", "Raisi"],
        "Salangen": ["Salangen"],
        "Senja": ["Senja"],
        "Skjervøy": ["Skjervøy"],
        "Storfjord": ["Storfjord - Omasvuotna - Omasvuono", "Storfjord", "Omasvuotna", "Omasvuono"],
        "Sørreisa": ["Sørreisa"],
        "Tjeldsund": ["Dielddanuorri - Tjeldsund", "Dielddanuorri", "Tjeldsund"],
        "Tromsø": ["Tromsø"]
    },
    "Finnmark": {
        "Alta": ["Alta"],
        "Berlevåg": ["Berlevåg"],
        "Båtsfjord": ["Båtsfjord"],
        "Gamvik": ["Gamvik"],
        "Hammerfest": ["Hammerfest - Hámmerfeasta", "Hammerfest", "Hámmerfeasta"],
        "Hasvik": ["Hasvik"],
        "Karasjok": ["Kárášjohka - Karasjok", "Kárášjohka", "Karasjok"],
        "Kautokeino": ["Guovdageaidnu - Kautokeino", "Guovdageaidnu", "Kautokeino"],
        "Lebesby": ["Lebesby"],
        "Loppa": ["Loppa"],
        "Måsøy": ["Måsøy"],
        "Nesseby": ["Unjárga - Nesseby", "Unjárga", "Nesseby"],
        "Nordkapp": ["Nordkapp"],
        "Porsanger": ["Porsanger - Porsángu - Porsanki", "Porsanger", "Porsángu", "Porsanki"],
        "Sør-Varanger": ["Sør-Varanger"],
        "Tana": ["Deatnu - Tana", "Deatnu", "Tana"],
        "Vadsø": ["Vadsø"],
        "Vardø": ["Vardø"]
    }
}

STANDARDFILTER = {
    "styrk_koder": [],
    "steder": [],
    "forhandsfilter_kommuner": [],
    "inkluder_hjemmekontor": True,
    "nokkelord": [],
}

class Avbrutt(Exception):
    """Ctrl-C eller Ctrl-D under en spørsmål; hopp tilbake til hovedmenyen."""


def les_inntast(spm):
    """None betyr tom linje (tilbake), Ctrl-C/Ctrl-D kaster Avbrutt."""
    try:
        svar = input(spm).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        raise Avbrutt from None
    return svar or None


def parse_tall(svar, antall):
    """'2 5-7' blir {2, 5, 6, 7}; None hvis noe ikke gir mening."""
    valgt = set()
    for bit in svar.replace(",", " ").split():
        grenser = bit.split("-")
        try:
            if len(grenser) == 1:
                tall = {int(bit)}
            elif len(grenser) == 2:
                fra, til = int(grenser[0]), int(grenser[1])
                if fra > til:
                    raise ValueError
                tall = set(range(fra, til + 1))
            else:
                return None
        except ValueError:
            return None
        if not tall or min(tall) < 1 or max(tall) > antall:
            return None
        valgt |= tall
    return valgt or None


def last_filter():
    try:
        with open(FILTER_FIL, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def omvendt_kommune_kart():
    """Normalisert stavelse -> visningsnavn den kan stammer fra."""
    kart = {}
    for kommuner in KOMMUNER_ETTER_FYLKE.values():
        for vis, stavelser in kommuner.items():
            for stavelse in stavelser:
                kart.setdefault(normaliser(stavelse), []).append(vis)
    return kart


def oppklar_stavelse(stavelse, rader, kart):
    """Gjenkjenn et lagret navn; ved navnekonflikt (to Herøy) vinner kommunen
    i et valgt fylke, ellers den første."""
    kandidater = kart.get(normaliser(stavelse), [])
    i_valgte = [k for k in kandidater if k in rader]
    return (i_valgte or kandidater or [stavelse])[0]


def stavelser_for(vis):
    """Alle skrivemåter en kommune kan ha i feeden."""
    for kommuner in KOMMUNER_ETTER_FYLKE.values():
        if vis in kommuner:
            return list(kommuner[vis])
    return [vis]


def meny_yrker(konfig, katalog):
    valgt = []
    for kode in konfig.get("styrk_koder", []):
        if kode not in valgt:
            valgt.append(kode)
    while True:
        soek = les_inntast("Søk yrke (navn eller kode), 'vis' = valgte, [tom linje] = ferdig")
        if soek is None:
            konfig["styrk_koder"] = sorted(valgt)
            return
        if soek.lower() == "vis":
            rader = [(kode, katalog.get(kode, "ukjent kode")) for kode in sorted(valgt)]
            if not rader:
                print("Ingen yrker valgt ennå.")
                continue
        else:
            ord_ = [normaliser(o) for o in soek.split()]
            treff = [(kode, navn) for kode, navn in sorted(katalog.items())
                     if all(o in normaliser(f"{kode} {navn}") for o in ord_)]
            if not treff:
                print("Ingen treff, prøv et annet ord.")
                continue
            rader = treff[:40]
            if len(treff) > len(rader):
                print(f"(viser de første {len(rader)} av {len(treff)} treff)")
        while True:
            for i, (kode, navn) in enumerate(rader, 1):
                merke = "x" if kode in valgt else " "
                print(f"  {i:3} [{merke}] {kode}  {navn}")
            svar = les_inntast("Tall slår av/på (f.eks. 1 3-5), [tom linje] = tilbake")
            if svar is None:
                break
            tall = parse_tall(svar, len(rader))
            if tall is None:
                print("Forstod ikke tallene, prøv igjen.")
                continue
            for t in tall:
                kode = rader[t - 1][0]
                if kode in valgt:
                    valgt.remove(kode)
                else:
                    valgt.append(kode)


def meny_steder(konfig):
    fylker = list(KOMMUNER_ETTER_FYLKE)
    lagret = list(konfig.get("steder", []))
    ekstra = [s for s in lagret if s not in fylker]
    while True:
        rader = fylker + ekstra
        for i, navn in enumerate(rader, 1):
            merke = "x" if navn in lagret else " "
            print(f"  {i:3} [{merke}] {navn}")
        svar = les_inntast("Tall slår av/på, 'legg til <sted>' for annet sted, [tom linje] = ferdig")
        if svar is None:
            konfig["steder"] = [f for f in fylker if f in lagret] + ekstra
            return
        if svar.lower().startswith("legg til "):
            nytt = svar[len("legg til "):].strip()
            if not nytt:
                print("Skriv et stedsnavn etter 'legg til'.")
            elif any(n.lower() == nytt.lower() for n in lagret):
                print(f"'{nytt}' står i listen fra før.")
            else:
                ekstra.append(nytt)
                lagret.append(nytt)
            continue
        tall = parse_tall(svar, len(rader))
        if tall is None:
            print("Forstod ikke tallene, prøv igjen.")
            continue
        for t in tall:
            navn = rader[t - 1]
            if navn in lagret:
                lagret.remove(navn)
                if navn in ekstra:
                    ekstra.remove(navn)
            else:
                lagret.append(navn)


def meny_kommuner(konfig):
    omvendt = omvendt_kommune_kart()
    rader = {}
    for fylke, kommuner in KOMMUNER_ETTER_FYLKE.items():
        if fylke in konfig.get("steder", []):
            for vis, stavelser in kommuner.items():
                rader[vis] = stavelser
    valgt = {}
    for stavelse in konfig.get("forhandsfilter_kommuner", []):
        vis = oppklar_stavelse(stavelse, rader, omvendt)
        valgt.setdefault(vis, rader.get(vis, [stavelse]))
    if not rader:
        print("Velg steder først, så kommer kommunene i dem opp her.")
        return
    while True:
        liste = list(rader) + [v for v in valgt if v not in rader]
        for i, vis in enumerate(liste, 1):
            merke = "x" if vis in valgt else " "
            print(f"  {i:3} [{merke}] {vis}")
        svar = les_inntast("Tall slår av/på, 'alle'/'ingen', [tom linje] = ferdig")
        if svar is None:
            konfig["forhandsfilter_kommuner"] = [s for vis in liste if vis in valgt for s in valgt[vis]]
            return
        if svar.lower() == "alle":
            valgt = {vis: rader.get(vis, [vis]) for vis in liste}
            continue
        if svar.lower() == "ingen":
            valgt = {}
            continue
        tall = parse_tall(svar, len(liste))
        if tall is None:
            print("Forstod ikke tallene, prøv igjen.")
            continue
        for t in tall:
            vis = liste[t - 1]
            if vis in valgt:
                del valgt[vis]
            else:
                valgt[vis] = rader.get(vis, [vis])


def meny_nokkelord(konfig):
    ordliste = list(konfig.get("nokkelord", []))
    while True:
        if ordliste:
            for i, ord_ in enumerate(ordliste, 1):
                print(f"  {i:3} {ord_}")
        else:
            print("  (ingen)")
        svar = les_inntast("'legg til <ord>' legger til, tall sletter, [tom linje] = ferdig")
        if svar is None:
            konfig["nokkelord"] = ordliste
            return
        if svar.lower().startswith("legg til "):
            nytt = svar[len("legg til "):].strip()
            if not nytt:
                print("Skriv et ord eller en frase etter 'legg til'.")
            elif nytt.lower() in (o.lower() for o in ordliste):
                print(f"'{nytt}' står i listen fra før.")
            else:
                ordliste.append(nytt)
            continue
        tall = parse_tall(svar, len(ordliste))
        if tall is None:
            print("Forstod ikke tallene, prøv igjen.")
            continue
        for t in sorted(tall, reverse=True):
            ordliste.pop(t - 1)


def lagre_filter(konfig, katalog):
    ukjente = [kode for kode in konfig.get("styrk_koder", []) if kode not in katalog]
    if ukjente:
        print("Ukjente STYRK-koder (sjekk styrk08.csv): " + ", ".join(ukjente))
        try:
            svar = input("Lagre likevel? (j/n): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False
        if svar not in ("j", "ja"):
            return False
    ferdig = {nokkel: konfig.get(nokkel, standard) for nokkel, standard in STANDARDFILTER.items()}
    for nokkel, verdi in konfig.items():
        ferdig.setdefault(nokkel, verdi)
    with open(FILTER_FIL, "w", encoding="utf-8") as f:
        json.dump(ferdig, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return True


def hovedmeny():
    konfig = last_filter()
    katalog = last_styrk_katalog()
    while True:
        print(f"\nFilter i {FILTER_FIL}")
        print(f"  1 yrker          {len(konfig.get('styrk_koder', []))} valgt")
        print(f"  2 steder         {', '.join(konfig.get('steder', [])) or 'ingen'}")
        print(f"  3 kommuner       {len(konfig.get('forhandsfilter_kommuner', []))} valgt")
        print(f"  4 hjemmekontor   {'på' if konfig.get('inkluder_hjemmekontor', True) else 'av'}")
        print(f"  5 nokkelord      {', '.join(konfig.get('nokkelord', [])) or 'ingen'}")
        try:
            svar = input("Velg tall, 'lagre' eller 'avbryt': ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nAvbrutt – ingen endringer lagret.")
            return
        valgt_meny = {
            "1": lambda: meny_yrker(konfig, katalog),
            "2": lambda: meny_steder(konfig),
            "3": lambda: meny_kommuner(konfig),
            "5": lambda: meny_nokkelord(konfig),
        }
        if svar == "lagre":
            if lagre_filter(konfig, katalog):
                print(f"Lagret til {FILTER_FIL}.")
                return
        elif svar == "avbryt":
            print("Avslutter uten å lagre.")
            return
        elif svar == "4":
            konfig["inkluder_hjemmekontor"] = not konfig.get("inkluder_hjemmekontor", True)
        elif svar in valgt_meny:
            try:
                valgt_meny[svar]()
            except Avbrutt:
                pass
        else:
            print("Velg 1-5, 'lagre' eller 'avbryt'.")


if __name__ == "__main__":
    hovedmeny()
