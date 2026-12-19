"""Teknologi-ordliste: finner kjente teknologier i tittel og beskrivelse.

Ordlisten kan redigeres fritt – analysen og grafen følger den automatisk.
"""
import html
import re

ORDLISTE = [
    "Python", "C#", ".NET", "Java", "JavaScript", "TypeScript", "React",
    "Angular", "Vue", "SQL", "PostgreSQL", "Azure", "AWS", "Google Cloud",
    "Docker", "Kubernetes", "Linux", "Git", "CI/CD", "Power BI",
    "Maskinlæring", "AI", "Kunstig intelligens", "Sikkerhet", "Nettverk",
    "Microsoft 365", "Entra ID", "Intune", "API", "REST",
]

# Forhåndskompilerte mønstre med ordgrense, så 'api' ikke treffer 'apiary' og
# 'Java' ikke treffer 'JavaScript' – samme grenseteknikk som matcher_kriterier bruker.
MONSTRE = {t: re.compile(rf"(?<![a-z0-9]){re.escape(t.lower())}(?![a-z0-9])") for t in ORDLISTE}


def vask_tekst(tekst):
    """Fjern HTML-tagger og gjenopprett escapede tegn ('&amp;' → '&')."""
    if not tekst:
        return ""
    ren = re.sub(r"<[^>]+>", " ", tekst)
    ren = html.unescape(ren)
    return " ".join(ren.split())


def finn_teknologier(tittel, beskrivelse):
    """Returner ordlistens teknologier som finnes i tittel + beskrivelse, i ordlistens rekkefølge."""
    fulltekst = vask_tekst(f"{tittel or ''} {beskrivelse or ''}").lower()
    return [t for t in ORDLISTE if MONSTRE[t].search(fulltekst)]
