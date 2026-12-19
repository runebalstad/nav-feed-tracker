"""Varsler om nye treff. Kanalene slås på ved å fylle ut .env; tomt = av."""
import json
import os
import smtplib
import ssl
from email.message import EmailMessage

import requests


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


def send_epost(tekst, antall):
    vert = os.getenv("SMTP_VERT", "").strip()
    bruker = os.getenv("EPOST_BRUKER", "").strip()
    passord = os.getenv("EPOST_PASSORD", "").strip()
    mottaker = os.getenv("EPOST_TIL", "").strip()
    if not (vert and bruker and passord and mottaker):
        return
    msg = EmailMessage()
    msg["Subject"] = f"nav-feed-tracker: {antall} nye stillinger"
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
        send_epost(tekst, len(rader))
    except Exception as feil:
        print(f"E-postvarsel feilet: {feil}")
