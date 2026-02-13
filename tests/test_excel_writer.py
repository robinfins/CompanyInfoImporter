"""Tester for ExcelWriter - verifiserer at API-resultater skrives korrekt til Excel."""

import os
import tempfile
import unittest

import openpyxl

from excel.writer import ExcelWriter
from models.company import APIResult, BeneficialOwner, KravSummary


class TestExcelWriter(unittest.TestCase):
    def setUp(self):
        """Opprett en midlertidig Excel-fil med testdata i kolonne A."""
        self.tmp = tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False)
        self.tmp.close()

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.cell(row=1, column=1, value="Organisasjonsnummer")
        ws.cell(row=2, column=1, value="912345678")
        ws.cell(row=3, column=1, value="987654321")
        ws.cell(row=4, column=1, value="111222333")
        wb.save(self.tmp.name)
        wb.close()

    def tearDown(self):
        os.unlink(self.tmp.name)

    def test_write_krav_results(self):
        """Tester at krav/betalinger skrives til riktige celler i hovedarket."""
        results = {
            "912345678": APIResult(
                org_number="912345678",
                api_name="krav_og_betalinger",
                success=True,
                data={},
                krav_summary=[
                    KravSummary(kravtype="Restskatt", kravbeskrivelse="Restskatt", gjenstaaende_beloep=15000),
                    KravSummary(kravtype="MVA", kravbeskrivelse="MVA", gjenstaaende_beloep=8500),
                ],
            ),
            "987654321": APIResult(
                org_number="987654321",
                api_name="krav_og_betalinger",
                success=True,
                data={"status": "Ingen krav funnet"},
            ),
            "111222333": APIResult(
                org_number="111222333",
                api_name="krav_og_betalinger",
                success=False,
                error_message="HTTP 403 Forbidden",
            ),
        }

        writer = ExcelWriter(self.tmp.name)
        writer.write_krav_results(results, start_col=2)
        writer.save()

        # Les tilbake og verifiser
        wb = openpyxl.load_workbook(self.tmp.name)
        ws = wb.active

        # Header-rad
        self.assertEqual(ws.cell(row=1, column=2).value, "Krav - Status")
        self.assertEqual(ws.cell(row=1, column=3).value, "Krav - Totalt utestående")
        self.assertEqual(ws.cell(row=1, column=4).value, "Krav - Detaljer")

        # Selskap 1: har krav
        self.assertEqual(ws.cell(row=2, column=2).value, "Data hentet")
        self.assertEqual(ws.cell(row=2, column=3).value, "23,500.00 NOK")
        self.assertIn("Restskatt", ws.cell(row=2, column=4).value)
        self.assertIn("MVA", ws.cell(row=2, column=4).value)

        # Selskap 2: ingen krav
        self.assertEqual(ws.cell(row=3, column=2).value, "Ingen krav funnet")

        # Selskap 3: feil
        self.assertIn("FEIL", ws.cell(row=4, column=2).value)
        self.assertIn("403", ws.cell(row=4, column=2).value)

        wb.close()

    def test_write_mva_results(self):
        """Tester at MVA-data skrives til hovedarket."""
        results = {
            "912345678": APIResult(
                org_number="912345678",
                api_name="mva",
                success=True,
                data={"fastsattMerverdiavgift": 42000, "termin": "2024-01"},
            ),
            "987654321": APIResult(
                org_number="987654321",
                api_name="mva",
                success=True,
                data={"status": "Ingen MVA-data funnet"},
            ),
        }

        writer = ExcelWriter(self.tmp.name)
        writer.write_mva_results(results, start_col=2)
        writer.save()

        wb = openpyxl.load_workbook(self.tmp.name)
        ws = wb.active

        self.assertEqual(ws.cell(row=1, column=2).value, "MVA - Status")
        self.assertEqual(ws.cell(row=1, column=3).value, "MVA - Detaljer")

        self.assertEqual(ws.cell(row=2, column=2).value, "Data hentet")
        self.assertIn("42000", ws.cell(row=2, column=3).value)

        self.assertEqual(ws.cell(row=3, column=2).value, "Ingen MVA-data funnet")

        wb.close()

    def test_write_rrh_results_separate_sheet(self):
        """Tester at reelle rettighetshavere skrives til eget ark med flere eiere."""
        results = {
            "912345678": APIResult(
                org_number="912345678",
                api_name="reelle_rettighetshavere",
                success=True,
                data={"reelleRettighetshavere": []},
                beneficial_owners=[
                    BeneficialOwner(
                        name="Ola Nordmann",
                        birth_date="1980-01-15",
                        citizenship="Norge",
                        residency="Norge",
                        position_type="eierandel",
                        position_size="50-74.99%",
                    ),
                    BeneficialOwner(
                        name="Kari Nordmann",
                        birth_date="1985-06-20",
                        citizenship="Norge",
                        residency="Norge",
                        position_type="stemmerett",
                        position_size="25-49.99%",
                    ),
                ],
            ),
            "987654321": APIResult(
                org_number="987654321",
                api_name="reelle_rettighetshavere",
                success=True,
                data={"status": "Ikke registreringspliktig"},
            ),
            "111222333": APIResult(
                org_number="111222333",
                api_name="reelle_rettighetshavere",
                success=False,
                error_message="HTTP 500 Internal Server Error",
            ),
        }

        writer = ExcelWriter(self.tmp.name)
        writer.write_rrh_results(results)
        writer.save()

        wb = openpyxl.load_workbook(self.tmp.name)
        self.assertIn("Reelle Rettighetshavere", wb.sheetnames)
        ws = wb["Reelle Rettighetshavere"]

        # Header
        self.assertEqual(ws.cell(row=1, column=1).value, "Organisasjonsnummer")
        self.assertEqual(ws.cell(row=1, column=3).value, "Navn")

        # Selskap 1: to rettighetshavere -> to rader
        self.assertEqual(ws.cell(row=2, column=1).value, "912345678")
        self.assertEqual(ws.cell(row=2, column=3).value, "Ola Nordmann")
        self.assertEqual(ws.cell(row=2, column=4).value, "1980-01-15")
        self.assertEqual(ws.cell(row=2, column=7).value, "eierandel")
        self.assertEqual(ws.cell(row=2, column=8).value, "50-74.99%")

        self.assertEqual(ws.cell(row=3, column=1).value, "912345678")
        self.assertEqual(ws.cell(row=3, column=3).value, "Kari Nordmann")
        self.assertEqual(ws.cell(row=3, column=7).value, "stemmerett")

        # Selskap 2: ikke registreringspliktig
        self.assertEqual(ws.cell(row=4, column=1).value, "987654321")
        self.assertEqual(ws.cell(row=4, column=2).value, "Ikke registreringspliktig")

        # Selskap 3: feil
        self.assertEqual(ws.cell(row=5, column=1).value, "111222333")
        self.assertIn("FEIL", ws.cell(row=5, column=2).value)

        wb.close()

    def test_combined_write_all_apis(self):
        """Tester at alle API-resultater kan skrives til samme fil uten konflikter."""
        krav = {
            "912345678": APIResult(
                org_number="912345678",
                api_name="krav_og_betalinger",
                success=True,
                data={},
                krav_summary=[
                    KravSummary(kravtype="Skatt", kravbeskrivelse="Skatt", gjenstaaende_beloep=5000),
                ],
            ),
        }
        mva = {
            "912345678": APIResult(
                org_number="912345678",
                api_name="mva",
                success=True,
                data={"fastsattMerverdiavgift": 10000},
            ),
        }
        rrh = {
            "912345678": APIResult(
                org_number="912345678",
                api_name="reelle_rettighetshavere",
                success=True,
                data={},
                beneficial_owners=[
                    BeneficialOwner(name="Test Person", birth_date="1990-03-10"),
                ],
            ),
        }

        writer = ExcelWriter(self.tmp.name)
        next_col = writer.write_krav_results(krav, start_col=2)
        writer.write_mva_results(mva, start_col=next_col)
        writer.write_rrh_results(rrh)
        writer.save()

        wb = openpyxl.load_workbook(self.tmp.name)
        ws = wb.active

        # Krav i kolonne B-D
        self.assertEqual(ws.cell(row=1, column=2).value, "Krav - Status")
        # MVA i kolonne E-F (etter krav)
        self.assertEqual(ws.cell(row=1, column=5).value, "MVA - Status")

        # RRH på eget ark
        self.assertIn("Reelle Rettighetshavere", wb.sheetnames)
        rrh_ws = wb["Reelle Rettighetshavere"]
        self.assertEqual(rrh_ws.cell(row=2, column=3).value, "Test Person")

        # Org.nr i kolonne A er uendret
        self.assertEqual(ws.cell(row=2, column=1).value, "912345678")

        wb.close()


if __name__ == "__main__":
    unittest.main()
