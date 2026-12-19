import json
import os
import tempfile
import unittest
from unittest import mock

import filter as rediger
from filter import (KOMMUNER_ETTER_FYLKE, STANDARDFILTER, omvendt_kommune_kart,
                    oppklar_stavelse, parse_tall, stavelser_for)
from main import last_styrk_katalog, normaliser

with open("filter.json", encoding="utf-8") as f:
    KONFIG = json.load(f)


class TestParseTall(unittest.TestCase):
    def test_ett_tall(self):
        self.assertEqual(parse_tall("2", 5), {2})

    def test_omraade_og_flere(self):
        self.assertEqual(parse_tall("1-3 5", 5), {1, 2, 3, 5})
        self.assertEqual(parse_tall("1, 4", 5), {1, 4})

    def test_ugyldige(self):
        for svar in ("0", "9", "abc", "1-3-5", "-2", "3-1", ""):
            self.assertIsNone(parse_tall(svar, 5), svar)


class TestKommunekart(unittest.TestCase):
    def test_alle_fylker_har_kommuner(self):
        self.assertEqual(len(KOMMUNER_ETTER_FYLKE), 15)
        self.assertEqual(sum(len(k) for k in KOMMUNER_ETTER_FYLKE.values()), 357)
        for kommuner in KOMMUNER_ETTER_FYLKE.values():
            self.assertTrue(kommuner)

    def test_tospraaklige_navn_har_flere_skrivemaater(self):
        self.assertIn("Snåase - Snåsa", stavelser_for("Snåsa"))
        self.assertIn("Kåfjord", stavelser_for("Kåfjord"))

    def test_ukjent_navn_lagres_som_det_er(self):
        self.assertEqual(stavelser_for("Gjemnesbygd"), ["Gjemnesbygd"])

    def test_navnekonflikt(self):
        kart = omvendt_kommune_kart()
        self.assertEqual(sorted(kart["heroy"]),
                         ["Herøy (Møre og Romsdal)", "Herøy (Nordland)"])


class TestOppklar(unittest.TestCase):
    def setUp(self):
        self.kart = omvendt_kommune_kart()

    def rader_for(self, *fylker):
        rader = {}
        for fylke in fylker:
            rader.update(KOMMUNER_ETTER_FYLKE[fylke])
        return rader

    def test_lavere_case_og_tegn_gjenkjennes(self):
        rader = self.rader_for("Trøndelag")
        self.assertEqual(oppklar_stavelse("averøy", rader, self.kart), "Averøy")

    def test_konflikt_velger_valgt_fylke(self):
        self.assertEqual(oppklar_stavelse("herøy", self.rader_for("Møre og Romsdal"), self.kart),
                         "Herøy (Møre og Romsdal)")
        self.assertEqual(oppklar_stavelse("herøy", self.rader_for("Nordland"), self.kart),
                         "Herøy (Nordland)")

    def test_ukjent_navn_gaar_gjennom(self):
        self.assertEqual(oppklar_stavelse("gjemnesbygd", {}, self.kart), "gjemnesbygd")


class TestLagreFilter(unittest.TestCase):
    def test_kanonisk_rekkefoelge_og_ekstra_noekler(self):
        with tempfile.TemporaryDirectory() as mappe:
            fil = os.path.join(mappe, "filter.json")
            konfig = dict(STANDARDFILTER, styrk_koder=["2512"], ekstra_noekkel="beholt")
            with mock.patch.object(rediger, "FILTER_FIL", fil):
                self.assertTrue(rediger.lagre_filter(konfig, {"2512": "Programvareutviklere"}))
            lagret = json.load(open(fil, encoding="utf-8"))
        self.assertEqual(list(lagret), list(STANDARDFILTER) + ["ekstra_noekkel"])
        self.assertEqual(lagret["ekstra_noekkel"], "beholt")

    def test_ukjent_kode_maa_bekreftes(self):
        with tempfile.TemporaryDirectory() as mappe:
            fil = os.path.join(mappe, "filter.json")
            konfig = dict(STANDARDFILTER, styrk_koder=["9999"])
            with mock.patch.object(rediger, "FILTER_FIL", fil), \
                 mock.patch("builtins.input", return_value="n"):
                self.assertFalse(rediger.lagre_filter(konfig, {}))
            self.assertFalse(os.path.exists(fil))


class TestLagretFilterGjenkjennes(unittest.TestCase):
    """Det som står i filter.json i dag må oppklare seg mot menyens data."""

    def test_kommuner_finnes_i_valgte_fylker(self):
        kart = omvendt_kommune_kart()
        rader = {}
        for fylke in KONFIG["steder"]:
            rader.update(KOMMUNER_ETTER_FYLKE[fylke])
        for navn in KONFIG["forhandsfilter_kommuner"]:
            self.assertIn(oppklar_stavelse(navn, rader, kart), rader, navn)

    def test_styrk_koder_finnes_i_katalogen(self):
        katalog = last_styrk_katalog()
        for kode in KONFIG["styrk_koder"]:
            self.assertIn(kode, katalog, kode)


if __name__ == "__main__":
    unittest.main()
