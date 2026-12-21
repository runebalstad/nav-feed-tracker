# nav-feed-tracker

Henter stillingsannonser fra Navs åpne stillingsfeed (`pam-stilling-feed`), beholder de som passer yrkeskodene (STYRK-08) og stedene i `filter.json`, og teller hvilke ESCO-kompetanser og teknologier (ordlisten i `teknologi.py`) som går igjen i dem.

Hver kjøring fortsetter fra et bokmerke i en lokal SQLite-database, så bare nye endringer hentes. Stengte annonser, annonser med utgått frist og annonser som ikke lenger passer filteret slettes. Resultatet skrives til `relevante_stillinger.csv` (sortert etter poengsum, med yrkesnavn fra SSBs STYRK-08-katalog og klikkbare annonse-lenker i Excel/LibreOffice), en samlet `rapport.html` og fire diagrammer: `topp_kompetanser.png` (ESCO), `topp_teknologier.png`, `topp_arbeidsgivere.png` og `trend.png` (utvikling over tid, fra og med andre dags kjøring). Soknadsfristene med ISO-dato legges også i kalenderfilen `frister.ics`.

Annonser får en poengsum i CSV-en og rapporten: hvert nøkkelord fra `filter.json` teller 3, hver ordliste-teknologi 2 og hver ESCO-kompetanse 1 poeng.

![Topp teknologier blant relevante stillinger](docs/topp_teknologier.png)

## Oppsett

```bash
git clone git@github.com:runebalstad/nav-feed-tracker.git
cd nav-feed-tracker
pip install -r requirements.txt
```

### API-token
Uten token i `.env` henter skriptet Navs offentlige test-token, som holder til å prøve det ut (se [dokumentasjonen til pam-stilling-feed](https://navikt.github.io/pam-stilling-feed/)). For daglig bruk ber du Nav om et personlig token:

1. Send en e-post til `nav.team.arbeidsplassen@nav.no`, for eksempel slik:

> **Emne:** Forespørsel om privat API-token til pam-stilling-feed
>
> Hei,
>
> Jeg ønsker å registrere meg som konsument og be om et privat API-token for bruk mot `pam-stilling-feed`. Jeg bekrefter herved skriftlig at jeg har lest og godtar bruksvilkårene for tjenesten.
>
> * **Identifikator / prosjekt:** nav-feed-tracker (personlig analyseprosjekt)
> * **Kontaktperson:** [Ditt fulle navn]
> * **Kontakt-e-post:** [Din e-postadresse]
> * **Kontakttelefon:** [Ditt telefonnummer]
> * **Bruksmønster:** Kjører inkrementell synkronisering én gang i døgnet via `next_url` og sletter utløpte/inaktive annonser fortløpende i tråd med vilkårene.
>
> På forhånd takk for hjelpen!
>
> Vennlig hilsen  
> [Ditt navn]

2. Kopier `.env.example` til `.env` og lim inn tokenet du får tilbake:
```bash
cp .env.example .env
```
```env
NAV_API_TOKEN=lim_inn_tokenet_du_fikk_fra_nav_her
```

## Bruk
Enklest er den interaktive menyen. Den søker yrkesnavn fra `styrk08.csv` slik at du slipper å slå opp kodene, og kommunene i forhandsfilteret settes automatisk etter fylkesvalget:
```bash
python filter.py
```
Det går også an å redigere `filter.json` for hånd (alle STYRK-08-kodene står i `styrk08.csv`). Uansett metode kjører du så:
```bash
python main.py                        # inkrementell sync, maks 15 sider per kjøring
python main.py --maks-sider 5         # begrens antall sider
python main.py --alle-sider           # les hele feeden i én kjøring
python main.py --dager-tilbake 7      # ved første kjøring: bare endringer siste 7 dager
python main.py --liste                # vis aktuelle annonser i terminalen, tidligste frist først
```

For daglig kjøring holder én cron-linje:
```cron
30 6 * * *  cd /sti/til/nav-feed-tracker && /usr/bin/python3 main.py >> sync.log 2>&1
```

Testene kjøres med `python -m unittest`, og kjøres automatisk ved push og pull request via GitHub Actions (`.github/workflows/test.yml`).

## Varsler
Nye treff siden forrige kjøring kan meldes på Discord, Slack eller e-post. Kanalene slås på ved å fylle ut felt i `.env` (tomt felt = av):

```env
DISCORD_WEBHOOK_URL=
SLACK_WEBHOOK_URL=

# Varsle når en frist utløper innen så mange dager (tomt eller 0 = av)
FRIST_DAGER=3

SMTP_VERT=smtp.gmail.com
SMTP_PORT=587
EPOST_BRUKER=din.epost@gmail.com
EPOST_PASSORD=app-passord-fra-google
EPOST_TIL=din.epost@gmail.com
```

For Gmail må `EPOST_PASSORD` være et app-passord fra Google (myaccount.google.com/apppasswords). Ved første kjøring med `--dager-tilbake` varsles det ikke – da er alle treff «nye». Fristvarslerne går én gang per annonse og frist, så de ikke gjentas hver dag.

## Søknader (`soknad.py`)

For hver relevante stilling i databasen kan du få en søknadse-post skrevet av Claude og sendt med Gmail. Nøklene i `.env`:

```ini
CLAUDE_API_KEY=sk-ant-…
CLAUDE_MODEL=claude-sonnet-5-5        # valgfritt
GMAIL_USER=din@gmail.com              # avsender (app-passord i GMAIL_APP_PASSWORD)
SOKNAD_TIL=din@gmail.com              # mottaker – som standard deg selv
```

Skriv gjerne din bakgrunn (utdanning, erfaring) i `bakgrunn.txt`, så bruker Claude den i stedet for å etterlate plassholdere.

```bash
python soknad.py                  # én søknad, nyeste usendte stilling først
python soknad.py --antall 3      # tre stk
python soknad.py --uuid <id>     # én bestemt stilling
python soknad.py --lagre-kun     # bare kladd, ingen e-post sendes
python soknad.py --status        # vis alle søknader med status
python soknad.py --sett-status <uuid> intervju   # oppdater status (kladd, sendt, intervju, avslag)
```

Kladdene havner i `soknader/` (datert fil per stilling), og hver søknad logges i en `soknader`-tabell i databasen så den ikke sendes på nytt. Nyere søknader får status `kladd` eller `sendt` automatisk; med `--sett-status` merker du intervju og avslag selv. `--status` viser listen og påpeker sendte søknader som har vært ute i over to uker uten svar. E-posten går alltid til deg selv – du leser den gjennom og videresender selv til arbeidsgiveren.

## Data og lisens
Koden er MIT-lisensiert. Stillingsdataene kommer fra [Nav Arbeidsplassen (pam-stilling-feed)](https://navikt.github.io/pam-stilling-feed/) under Norsk lisens for offentlige data (NLOD), og yrkesklassifiseringen fra [SSB STYRK-08](https://www.ssb.no/klassifikasjoner/6).
