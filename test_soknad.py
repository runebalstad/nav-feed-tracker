import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import soknad
from soknad import (
    lag_prompt,
    lag_soknadstekst,
    lagre_kladd,
    les_bakgrunn,
    rensk_emnelinje,
    send_epost,
    velg_stillinger,
)

STILLING = {
    "uuid": "abc123def0",
    "tittel": "Backendutvikler",
    "arbeidsgiver": "Skatteetaten",
    "sted": "Trondheim",
    "soknadsfrist": "2027-01-10",
    "lenke": "https://arbeidsplassen.nav.no/stillinger/stilling/abc123def0",
    "filterdata": json.dumps({"title": "Backendutvikler", "description": "Vi bygger i Java og PostgreSQL."}),
}


class TestLagPrompt(unittest.TestCase):
    def test_inneholder_annonsen_og_reglene(self):
        prompt = lag_prompt(STILLING)
        self.assertIn("Backendutvikler", prompt)
        self.assertIn("Skatteetaten", prompt)
        # Beskrivelsen leses ut av filterdata når feltet beskrivelse ikke er satt.
        self.assertIn("Vi bygger i Java og PostgreSQL.", prompt)
        self.assertIn("Ikke dikte erfaring", prompt)
        self.assertNotIn("Min bakgrunn", prompt)

    def test_bakgrunn_med_naar_den_finnes(self):
        prompt = lag_prompt(STILLING, bakgrunn="10 år med Java.")
        self.assertIn("10 år med Java.", prompt)

    def test_mangler_felt_becomes_ikke_oppgitt(self):
        prompt = lag_prompt({"uuid": "x"})
        self.assertIn("ikke oppgitt", prompt)


class TestRenskEmnelinje(unittest.TestCase):
    def test_fjerner_emnefoerst(self):
        self.assertEqual(rensk_emnelinje("Emne: Søknad\n\nHei"), "Hei")

    def test_fjerner_uthevet_emnefoerst(self):
        self.assertEqual(rensk_emnelinje("**Emne:** Søknad\n\nHei"), "Hei")

    def test_lar_brodtekst_staa(self):
        self.assertEqual(rensk_emnelinje("Hei\n\nEmne: noe midt i teksten"), "Hei\n\nEmne: noe midt i teksten")


class TestLagSoknadstekst(unittest.TestCase):
    def svar(self, tekst):
        return {"content": [{"type": "text", "text": tekst}]}

    def test_slaar_sammen_tekstblokker(self):
        session = mock.Mock()
        session.post.return_value.json.return_value = self.svar("Første del.")
        session.post.return_value.raise_for_status = mock.Mock()
        tekst = lag_soknadstekst(STILLING, session=session, api_nokkel="nokkel", modell="m")
        self.assertEqual(tekst, "Første del.")

    def test_sendt_modell_og_prompt(self):
        session = mock.Mock()
        session.post.return_value.json.return_value = self.svar("ok")
        session.post.return_value.raise_for_status = mock.Mock()
        lag_soknadstekst(STILLING, session=session, api_nokkel="nokkel", modell="claude-haiku-5-5", bakgrunn="Bakgrunn her.")
        args, kwargs = session.post.call_args
        self.assertEqual(kwargs["headers"]["x-api-key"], "nokkel")
        self.assertEqual(kwargs["json"]["model"], "claude-haiku-5-5")
        self.assertIn("Bakgrunn her.", kwargs["json"]["messages"][0]["content"])

    def test_mangler_nokkel(self):
        with mock.patch.dict("os.environ", {"CLAUDE_API_KEY": ""}, clear=False):
            with self.assertRaises(SystemExit):
                lag_soknadstekst(STILLING, session=mock.Mock(), api_nokkel="")

    def test_tomt_svar(self):
        session = mock.Mock()
        session.post.return_value.json.return_value = {"content": [{"type": "text", "text": "  "}]}
        session.post.return_value.raise_for_status = mock.Mock()
        with self.assertRaises(SystemExit):
            lag_soknadstekst(STILLING, session=session, api_nokkel="nokkel")


class TestLagreKladd(unittest.TestCase):
    def test_skriver_emne_og_tekst(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(soknad, "KLADDE_MAPPE", Path(tmp)):
                fil = lagre_kladd("abc123def0456", "Søknad: Backendutvikler", "Hei\n\nMvh meg")
                innhold = Path(fil).read_text(encoding="utf-8")
        self.assertIn("Emne: Søknad: Backendutvikler", innhold)
        self.assertIn("Mvh meg", innhold)
        self.assertTrue(str(fil).endswith("-abc123de.txt"))


class TestSendEpost(unittest.TestCase):
    def _send(self, **kwargs):
        with mock.patch("smtplib.SMTP_SSL") as smtp:
            smtp.return_value.__enter__ = lambda s: s
            smtp.return_value.__exit__ = mock.Mock(return_value=False)
            mottaker = send_epost("Emne", "Tekst", **kwargs)
        kall = smtp.call_args
        return mottaker, smtp.return_value, kall

    def test_bruker_gmail_og_465(self):
        _, _, kall = self._send(fra="meg@gmail.com", passord="a" * 16, til="deg@gmail.com")
        self.assertEqual(kall.args, ("smtp.gmail.com", 465))
        self.assertIn("context", kall.kwargs)

    def test_melding_fra_til_og_emne(self):
        mottaker, server, _ = self._send(fra="meg@gmail.com", passord="a" * 16, til="deg@gmail.com")
        msg = server.send_message.call_args.args[0]
        self.assertEqual(mottaker, "deg@gmail.com")
        self.assertEqual(msg["From"], "meg@gmail.com")
        self.assertEqual(msg["To"], "deg@gmail.com")
        self.assertEqual(msg["Subject"], "Emne")

    def test_fjerner_mellomrom_i_app_passord(self):
        _, server, _ = self._send(fra="meg@gmail.com", passord="ab cd ef gh ij kl mn op", til="deg@gmail.com")
        server.login.assert_called_once_with("meg@gmail.com", "abcdefghijklmnop")

    def test_mangler_passord(self):
        miljoe = mock.patch.dict("os.environ", {"GMAIL_USER": "", "GMAIL_APP_PASSWORD": ""}, clear=False)
        with miljoe, self.assertRaises(SystemExit):
            send_epost("Emne", "Tekst", fra="", passord="", til="deg@gmail.com")


class TestVelgStillinger(unittest.TestCase):
    def _db(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute(
            "CREATE TABLE stillinger (uuid TEXT PRIMARY KEY, tittel TEXT, arbeidsgiver TEXT, sted TEXT, "
            "styrk08 TEXT, esco_kompetanser TEXT, funnet_teknologi TEXT, soknadsfrist TEXT, publisert TEXT, lenke TEXT, filterdata TEXT)"
        )
        conn.execute("CREATE TABLE soknader (uuid TEXT PRIMARY KEY, emne TEXT, fil TEXT, sendt_til TEXT, tidspunkt TEXT)")
        rader = [
            ("eldste", "Eldst", "A", "", "", "", "", "", "2026-12-01", "", "{}"),
            ("nyeste", "Nyest", "B", "", "", "", "", "", "2026-12-20", "", "{}"),
            ("sendt", "Sendt", "C", "", "", "", "", "", "2026-12-25", "", "{}"),
        ]
        conn.executemany(
            "INSERT INTO stillinger (uuid, tittel, arbeidsgiver, sted, styrk08, esco_kompetanser, "
            "funnet_teknologi, soknadsfrist, publisert, lenke, filterdata) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            rader,
        )
        conn.execute("INSERT INTO soknader (uuid) VALUES ('sendt')")
        return conn

    def test_nyeste_usendte_foerst(self):
        conn = self._db()
        valgt = velg_stillinger(conn, antall=1)
        self.assertEqual([s["uuid"] for s in valgt], ["nyeste"])

    def test_hopper_over_sendte(self):
        conn = self._db()
        valgt = velg_stillinger(conn, antall=5)
        self.assertEqual([s["uuid"] for s in valgt], ["nyeste", "eldste"])

    def test_uuid_troer_ikke_sendt_markering(self):
        conn = self._db()
        valgt = velg_stillinger(conn, uuid="sendt")
        self.assertEqual(valgt[0]["tittel"], "Sendt")

    def test_ukjent_uuid(self):
        with self.assertRaises(SystemExit):
            velg_stillinger(self._db(), uuid="finnes-ikke")


class TestLesBakgrunn(unittest.TestCase):
    def test_mangler_fil(self):
        self.assertEqual(les_bakgrunn(Path("/finnes/ikke.txt")), "")

    def test_leser_fil(self):
        with tempfile.TemporaryDirectory() as tmp:
            fil = Path(tmp) / "b.txt"
            fil.write_text("  10 år med Python.  ", encoding="utf-8")
            self.assertEqual(les_bakgrunn(fil), "10 år med Python.")


if __name__ == "__main__":
    unittest.main()
