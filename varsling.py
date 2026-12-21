"""Varsler om nye treff og frister som utløper. Kanalene slås på ved å fylle ut .env; tomt = av."""
import json
import os
import re
import smtplib
import ssl
from datetime import date, timedelta
from email.message import EmailMessage

import requests

ISO_DATO = re.compile(r"^(\d{4}-\d{2}-\d{2})")


def frist_dato(soknadsfrist):
    """ISO-datoen i fristfeltet ('2026-01-15' eller '2026-01-15T23:59'), eller None for fritekst ('15. januar', 'Snarest')."""
    treff = ISO_DATO.match((soknadsfrist or "").strip())
    if not treff:
        return None
    try:
        return date.fromisoformat(treff.group(1))
    except ValueError:
        return None


def har_kanal():
    """Sann når minst én varslingskanal er satt opp i .env."""
    epost_satt = bool(os.getenv("SMTP_VERT", "").strip() and os.getenv("EPOST_TIL", "").strip())
    return bool(os.getenv("DISCORD_WEBHOOK_URL", "").strip()
                or os.getenv("SLACK_WEBHOOK_URL", "").strip()
                or epost_satt)


def bygg_tekst(rader):
    deler = []
    for tittel, arbeidsgiver, sted, frist, lenke, teknologier in rader:
        try:
            tech = ", ".join(json.loads(teknologier or "[]"))
        except ValueError:
            tech = ""
        linjer = [f"{tittel} – {arbeidsgiver} ({sted or 'sted ikke oppgitt'})"]
        if tech:
            linjer.append(f"Teknologi: {tech}")
        linjer.append(f"Frist: {frist or 'ikke oppgitt'}")
        linjer.append(lenke)
        deler.append("\n".join(linjer))
    return "\n\n".join(deler)


def send_webhook(tekst):
    for navn in ("DISCORD_WEBHOOK_URL", "SLACK_WEBHOOK_URL"):
        url = os.getenv(navn, "").strip()
        if not url:
            continue
        # Discord vil ha «content» og begrenser lengden; Slack vil ha «text».
        payload = {"content": tekst[:1900]} if "discord" in url else {"text": tekst}
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
        print(f"Varsel sendt til {navn.replace('_WEBHOOK_URL', '').lower()}.")


def send_epost(tekst, emne):
    vert = os.getenv("SMTP_VERT", "").strip()
    bruker = os.getenv("EPOST_BRUKER", "").strip()
    passord = os.getenv("EPOST_PASSORD", "").strip()
    mottaker = os.getenv("EPOST_TIL", "").strip()
    if not (vert and bruker and passord and mottaker):
        return
    msg = EmailMessage()
    msg["Subject"] = emne
    msg["From"] = bruker
    msg["To"] = mottaker
    msg.set_content(tekst)
    with smtplib.SMTP(vert, int(os.getenv("SMTP_PORT", "587"))) as server:
        server.starttls(context=ssl.create_default_context())
        server.login(bruker, passord)
        server.send_message(msg)
    print(f"Varsel sendt til {mottaker}.")


def varsle(conn, nye_uuider):
    """Send de nye treffene på kanalene som er satt opp. En feil på én kanal stopper ikke de andre."""
    if not nye_uuider:
        return
    plassholdere = ", ".join("?" * len(nye_uuider))
    rader = conn.execute(
        f"SELECT tittel, arbeidsgiver, sted, soknadsfrist, lenke, funnet_teknologi FROM stillinger WHERE uuid IN ({plassholdere})",
        nye_uuider,
    ).fetchall()
    if not rader:
        return
    tekst = f"{len(rader)} nye stillinger i filteret:\n\n" + bygg_tekst(rader)
    try:
        send_webhook(tekst)
    except Exception as feil:
        print(f"Webhook-varsel feilet: {feil}")
    try:
        send_epost(tekst, f"nav-feed-tracker: {len(rader)} nye stillinger")
    except Exception as feil:
        print(f"E-postvarsel feilet: {feil}")


def frister_for_varsling(conn, dager, idag=None):
    """Annonser hvis frist utløper i løpet av `dager` dager og som ikke er varslet for denne fristen før.

    Hver rad er (uuid, frist, tittel, arbeidsgiver, sted, lenke, teknologier).
    """
    idag = idag or date.today()
    grense = idag + timedelta(days=dager)
    varslet = {(r[0], r[1]) for r in conn.execute("SELECT uuid, frist FROM frist_varsler")}
    ut = []
    for rad in conn.execute("SELECT uuid, soknadsfrist, tittel, arbeidsgiver, sted, lenke, funnet_teknologi FROM stillinger"):
        dato = frist_dato(rad[1])
        if dato and idag <= dato <= grense and (rad[0], rad[1]) not in varslet:
            ut.append(tuple(rad))
    return ut


def varsle_frist(conn, dager):
    """Varsler én gang per annonse og frist om at søknadsfristen utløper innen `dager` dager."""
    if not har_kanal():
        return
    conn.execute("CREATE TABLE IF NOT EXISTS frist_varsler (uuid TEXT, frist TEXT, PRIMARY KEY (uuid, frist))")
    treff = frister_for_varsling(conn, dager)
    if not treff:
        return
    rader = [(tittel, arbeidsgiver, sted, frist, lenke, teknologier)
             for _, frist, tittel, arbeidsgiver, sted, lenke, teknologier in treff]
    flertall = "er" if len(rader) > 1 else ""
    tekst = f"{len(rader)} søknadsfrist{flertall} utløper innen {dager} dager:\n\n" + bygg_tekst(rader)
    try:
        send_webhook(tekst)
    except Exception as feil:
        print(f"Fristvarsel til webhook feilet: {feil}")
    try:
        send_epost(tekst, f"nav-feed-tracker: {len(rader)} frister utløper snart")
    except Exception as feil:
        print(f"Fristvarsel på e-post feilet: {feil}")
    conn.executemany("INSERT OR REPLACE INTO frist_varsler (uuid, frist) VALUES (?, ?)",
                     [(rad[0], rad[1]) for rad in treff])
    conn.commit()
