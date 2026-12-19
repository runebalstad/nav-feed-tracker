from datetime import date
import json
import os
import sqlite3
import unittest
from unittest import mock

import main
from main import er_aktuell_for_nedlasting, er_utlopt, excel_hyperlenke, fjern_uaktuelle, matcher_kriterier, normaliser, trygg_url
from teknologi import finn_teknologier, vask_tekst
from varsling import bygg_tekst

with open("filter.json", encoding="utf-8") as f:
    KONFIG = json.load(f)


class TestNormaliser(unittest.TestCase):
    def test_striper_tegnaksenter(self):
        self.assertEqual(normaliser("Averøy"), "averoy")
        self.assertEqual(normaliser("Trøndelag"), "trondelag")

    def test_tom_verdi(self):
        self.assertEqual(normaliser(None), "")


class TestErAktuell(unittest.TestCase):
    def test_ascii_skrivemate_treffes(self):
        entry = {"municipal": "Averoy", "title": "Utvikler"}
        self.assertTrue(er_aktuell_for_nedlasting(entry, KONFIG))

    def test_annen_kommune_bortsett_fra_eksternjobb(self):
        entry = {"municipal": "Bergen", "title": "Utvikler"}
        self.assertFalse(er_aktuell_for_nedlasting(entry, KONFIG))

    def test_eksternjobb_gaar_alltid_gjennom(self):
        entry = {"municipal": "Bergen", "title": "Utvikler med hjemmekontor"}
        self.assertTrue(er_aktuell_for_nedlasting(entry, KONFIG))

    def test_ukjent_kommune_slapp_igjennom(self):
        entry = {"municipal": "", "title": "Utvikler"}
        self.assertTrue(er_aktuell_for_nedlasting(entry, KONFIG))


class TestMatcherKriterier(unittest.TestCase):
    def ad(self, **overstyr):
        base = {
            "title": "Seniorutvikler",
            "description": "Vi søker en erfaren utvikler.",
            "categoryList": [{"categoryType": "STYRK08", "code": "2512"}],
            "workLocations": [{"city": "Ålesund", "municipal": "Ålesund", "county": "Møre og Romsdal"}],
        }
        base.update(overstyr)
        return base

    def test_treff_paa_kode_og_sted(self):
        self.assertTrue(matcher_kriterier(self.ad(), KONFIG))

    def test_feil_kode(self):
        annonse = self.ad(categoryList=[{"categoryType": "STYRK08", "code": "1111"}])
        self.assertFalse(matcher_kriterier(annonse, KONFIG))

    def test_navn_deker_for_kode_med_prefix(self):
        annonse = self.ad(categoryList=[{"categoryType": "STYRK08", "code": "25120"}])
        self.assertTrue(matcher_kriterier(annonse, KONFIG))

    def test_remote_beskrivelse_teller(self):
        annonse = self.ad(workLocations=[{"city": "Oslo", "municipal": "Oslo", "county": "Oslo"}],
                          description="Helt fjernarbeid er mulig.")
        self.assertTrue(matcher_kriterier(annonse, KONFIG))

    def test_nokkelord_treffer_bare_egne_ord(self):
        konfig = {"styrk_koder": ["2512"], "nokkelord": ["api"]}
        self.assertTrue(matcher_kriterier(self.ad(description="Erfaring med REST-API."), konfig))
        self.assertFalse(matcher_kriterier(self.ad(description="Vi bor ved en apiary."), konfig))


class TestTryggUrl(unittest.TestCase):
    def test_relativ_sti_fylles_paa(self):
        self.assertEqual(trygg_url("/api/v1/feed/abc"), "https://pam-stilling-feed.nav.no/api/v1/feed/abc")

    def test_riktig_vert_slapp_gjennom(self):
        self.assertEqual(trygg_url("https://pam-stilling-feed.nav.no/api/v1/feed"), "https://pam-stilling-feed.nav.no/api/v1/feed")

    def test_annen_vert_blokkeres(self):
        self.assertIsNone(trygg_url("https://eksempel.no/stjel-token"))
        self.assertIsNone(trygg_url(None))

    def test_relativ_lenke_kan_ikke_bytte_vert(self):
        self.assertEqual(trygg_url("@eksempel.no/x"), "https://pam-stilling-feed.nav.no/@eksempel.no/x")
        self.assertIsNone(trygg_url("//eksempel.no/x"))

    def test_http_uten_s_blokkeres(self):
        self.assertIsNone(trygg_url("http://pam-stilling-feed.nav.no/api/v1/feed"))


class TestNullKode(unittest.TestCase):
    def test_styrk_kode_null_krasjer_ikke(self):
        annonse = {"title": "Utvikler", "categoryList": [{"categoryType": "STYRK08", "code": None}]}
        self.assertFalse(matcher_kriterier(annonse, {"styrk_koder": ["2512"]}))


class TestApiHent(unittest.TestCase):
    def svar(self, kode):
        return mock.Mock(status_code=kode)

    def test_utlopt_eget_token_stopper_med_beskjed(self):
        session = mock.Mock(headers={})
        session.get.return_value = self.svar(401)
        with mock.patch.dict(os.environ, {"NAV_API_TOKEN": "eyJutlopt"}):
            with self.assertRaises(SystemExit):
                main.api_hent(session, "https://pam-stilling-feed.nav.no/api/v1/feed")
        self.assertEqual(session.get.call_count, 1)

    def test_offentlig_token_fornyes(self):
        session = mock.Mock(headers={})
        session.get.side_effect = [self.svar(401), self.svar(200)]
        with mock.patch.dict(os.environ, {"NAV_API_TOKEN": ""}), mock.patch.object(main, "hent_api_token", return_value="eyJny"):
            resp = main.api_hent(session, "https://pam-stilling-feed.nav.no/api/v1/feed")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(session.headers["Authorization"], "Bearer eyJny")


class TestErUtlopt(unittest.TestCase):
    IDAG = date(2026, 12, 18)

    def test_iso_dato_i_fortid(self):
        self.assertTrue(er_utlopt("2026-12-01", self.IDAG))
        self.assertTrue(er_utlopt("2026-12-17T23:59:00", self.IDAG))

    def test_iso_dato_i_dag_eller_senere(self):
        self.assertFalse(er_utlopt("2026-12-18", self.IDAG))
        self.assertFalse(er_utlopt("2027-01-15", self.IDAG))

    def test_fritekst_slettes_ikke(self):
        for frist in ("15. januar 2027", "1. mars", "Snarest", "Kontinuerlig", "", None):
            self.assertFalse(er_utlopt(frist, self.IDAG), frist)


class TestFjernUaktuelle(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute("CREATE TABLE stillinger (uuid TEXT PRIMARY KEY, styrk08 TEXT, filterdata TEXT)")

    def legg_inn(self, uuid, styrk, ad=None):
        self.conn.execute("INSERT INTO stillinger VALUES (?, ?, ?)", (uuid, styrk, json.dumps(ad) if ad else None))

    def uuids(self):
        return {r[0] for r in self.conn.execute("SELECT uuid FROM stillinger")}

    def test_fjernet_styrk_kode_sletter_gamle_rader(self):
        self.legg_inn("beholdes", "2512")
        self.legg_inn("slettes", "2511")
        fjern_uaktuelle(self.conn, {"styrk_koder": ["2512"], "steder": ["Trøndelag"]})
        self.assertEqual(self.uuids(), {"beholdes"})

    def test_rader_med_filterdata_sjekkes_mot_hele_filteret(self):
        ad = {"title": "Utvikler", "description": "", "categoryList": [{"categoryType": "STYRK08", "code": "2512"}],
              "workLocations": [{"city": "Bergen", "municipal": "Bergen", "county": "Vestland"}]}
        self.legg_inn("feil-sted", "2512", ad)
        fjern_uaktuelle(self.conn, KONFIG)
        self.assertEqual(self.uuids(), set())


class TestSynkroniser(unittest.TestCase):
    def test_manglende_status_sletter_ikke_og_sider_telles_riktig(self):
        import contextlib, io, tempfile
        sider = {
            "https://pam-stilling-feed.nav.no/api/v1/feed?last=true": {
                "id": "p1", "next_url": "/api/v1/feed/p2",
                "items": [{"id": "uten-status"}, {"id": "stengt", "_feed_entry": {"uuid": "stengt", "status": "INACTIVE"}}],
            },
            "https://pam-stilling-feed.nav.no/api/v1/feed/p2": {"id": "p2", "next_url": None, "items": []},
        }
        session = mock.Mock(headers={})
        session.get.side_effect = lambda url, timeout: mock.Mock(status_code=200, json=lambda: sider[url], raise_for_status=lambda: None)
        with tempfile.TemporaryDirectory() as mappe:
            db = os.path.join(mappe, "t.db")
            with mock.patch.multiple(main, DB_FIL=db, STYRK_FIL=os.path.join(mappe, "mangler.csv")), \
                 mock.patch.object(main, "ny_session", return_value=session), \
                 mock.patch.object(main, "hent_api_token", return_value="eyJx"), \
                 mock.patch.object(main, "eksporter_og_visualiser"):
                conn = main.sett_opp_database()
                for uuid in ("uten-status", "stengt"):
                    conn.execute("INSERT INTO stillinger (uuid) VALUES (?)", (uuid,))
                conn.commit()
                conn.close()
                utskrift = io.StringIO()
                with contextlib.redirect_stdout(utskrift):
                    main.synkroniser_og_filtrer()
                conn = sqlite3.connect(db)
                igjen = {r[0] for r in conn.execute("SELECT uuid FROM stillinger")}
                conn.close()
        self.assertEqual(igjen, {"uten-status"})
        self.assertIn("Leste 2 sider", utskrift.getvalue())
        self.assertIn("Side 2: +0 treff", utskrift.getvalue())


class TestTeknologi(unittest.TestCase):
    def test_finner_teknologi_uavhengig_av_case_og_html(self):
        funnet = finn_teknologier("Backend-utvikler", "<p>Vi bruker <b>REACT</b> og PostgreSQL.</p>")
        self.assertIn("React", funnet)
        self.assertIn("PostgreSQL", funnet)

    def test_ordgrenser(self):
        self.assertNotIn("API", finn_teknologier("Apiary-sjef", "Vi holder til ved en apiary."))
        self.assertIn("API", finn_teknologier("", "Erfaring med REST-API er et pluss."))
        self.assertNotIn("Java", finn_teknologier("JavaScript-utvikler", ""))
        self.assertIn("Java", finn_teknologier("", "Lang erfaring med Java og Spring."))

    def test_vask_tekst_fjerner_html(self):
        self.assertEqual(vask_tekst("<p>Hei &amp; velkommen</p>"), "Hei & velkommen")
        self.assertEqual(vask_tekst(None), "")


class TestExcelLenke(unittest.TestCase):
    def test_formel_med_escapede_anforselstegn(self):
        self.assertEqual(excel_hyperlenke('https://x.no/a"b', "Vis annonse"),
                         '=HYPERLINK("https://x.no/a""b"; "Vis annonse")')

    def test_tom_url_gir_tom_celle(self):
        self.assertEqual(excel_hyperlenke(None, "Vis annonse"), "")


class TestCsvFormelBeskyttelse(unittest.TestCase):
    def test_eksport_noytraliserer_formler_og_beholder_generert_lenke(self):
        import tempfile

        conn = sqlite3.connect(":memory:")
        conn.execute(
            "CREATE TABLE stillinger (uuid TEXT, tittel TEXT, arbeidsgiver TEXT, sted TEXT, styrk08 TEXT, "
            "esco_kompetanser TEXT, funnet_teknologi TEXT, soknadsfrist TEXT, publisert TEXT, lenke TEXT, filterdata TEXT)"
        )
        conn.execute(
            "INSERT INTO stillinger VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("1", '=HYPERLINK("https://example.invalid","Open")', " \t+SUM(1,1)", "Ålesund", "2512",
             "[]", "[]", "Snarest", "2026-12-18", "https://arbeidsplassen.nav.no/stilling/1", None),
        )
        with tempfile.TemporaryDirectory() as mappe:
            csv_fil = os.path.join(mappe, "stillinger.csv")
            with mock.patch.object(main, "CSV_FIL", csv_fil):
                main.eksporter_og_visualiser(conn, {"2512": "@SUM(1,1)"}, {"styrk_koder": ["2512"]})
            with open(csv_fil, encoding="utf-8-sig", newline="") as fil:
                rad = next(main.csv.DictReader(fil, delimiter=";"))
        conn.close()
        self.assertEqual(rad["tittel"], '\'=HYPERLINK("https://example.invalid","Open")')
        self.assertEqual(rad["arbeidsgiver"], "' \t+SUM(1,1)")
        self.assertEqual(rad["yrkesnavn_styrk08"], "'@SUM(1,1)")
        self.assertEqual(rad["lenke"], '=HYPERLINK("https://arbeidsplassen.nav.no/stilling/1"; "Vis annonse")')


class TestVarsling(unittest.TestCase):
    def test_bygg_tekst_inneholder_tittel_teknologi_frist_og_lenke(self):
        rad = ("Utvikler", "ACME AS", "Ålesund", "", "https://eksempel.no/stilling", '["Python", "React"]')
        tekst = bygg_tekst([rad])
        self.assertIn("Utvikler – ACME AS (Ålesund)", tekst)
        self.assertIn("Teknologi: Python, React", tekst)
        self.assertIn("Frist: ikke oppgitt", tekst)
        self.assertIn("https://eksempel.no/stilling", tekst)

    def test_bygg_tekst_uten_teknologi_gir_ingen_tech_linje(self):
        rad = ("Utvikler", "ACME AS", "", "", "https://eksempel.no/stilling", None)
        tekst = bygg_tekst([rad])
        self.assertNotIn("Teknologi:", tekst)
        self.assertIn("Frist: ikke oppgitt", tekst)


if __name__ == "__main__":
    unittest.main()
