"""Fast API smoke checks for health, Excel upload validation, and download paths."""

import asyncio
import io
import json
import unittest

from fastapi import HTTPException
from starlette.datastructures import FormData, UploadFile

from backend.main import _parse_agencies, _report_path, _tiene_carga_completa, _validate_uploads, health
from backend.exportar_excel import obtener_plantilla


class ApiSecuritySmokeTests(unittest.TestCase):
    def test_health_is_available(self):
        self.assertEqual(asyncio.run(health())["status"], "ok")

    def test_non_excel_content_is_rejected(self):
        upload = UploadFile(filename="impostor.xlsx", file=io.BytesIO(b"not an Excel file"))
        with self.assertRaises(HTTPException) as raised:
            _validate_uploads([upload])
        self.assertEqual(raised.exception.status_code, 415)

    def test_download_does_not_accept_traversal(self):
        with self.assertRaises(HTTPException) as raised:
            _report_path("2026", "09", "..\\secret.xlsx")
        self.assertEqual(raised.exception.status_code, 404)

    def test_unknown_report_is_not_found(self):
        with self.assertRaises(HTTPException) as raised:
            _report_path(
                "2026", "09", "reporte_afluencia_mg_20260922_153000_"
                "0123456789abcdef0123456789abcdef.xlsx"
            )
        self.assertEqual(raised.exception.status_code, 404)

    def test_dynamic_agency_configuration_accepts_manager_initials(self):
        form = FormData({
            "agencies": json.dumps([
                {
                    "id": 7,
                    "nombre": "Jetour Chihuahua",
                    "gerentes": [{"nombre": "Gerente Jetour", "inicial": "J"}],
                }
            ])
        })
        self.assertEqual(_parse_agencies(form)[0]["gerentes"][0]["inicial"], "J")

    def test_agency_can_have_no_manager_and_ignores_an_empty_editor_row(self):
        form = FormData({
            "agencies": json.dumps([{
                "id": 8,
                "nombre": "MG Delicias",
                "gerentes": [{"nombre": "", "inicial": ""}],
            }])
        })
        self.assertEqual(_parse_agencies(form)[0]["gerentes"], [])

    def test_only_complete_agency_uploads_are_selected(self):
        self.assertTrue(_tiene_carga_completa([object(), object(), object()]))
        self.assertFalse(_tiene_carga_completa([object(), None, object()]))
        self.assertFalse(_tiene_carga_completa([None, None, None]))

    def test_report_templates_exist_for_both_brands(self):
        self.assertEqual(obtener_plantilla("mg").name, "template MG.xlsx")
        self.assertEqual(obtener_plantilla("jetour").name, "template JETOUR.xlsx")


if __name__ == "__main__":
    unittest.main()
