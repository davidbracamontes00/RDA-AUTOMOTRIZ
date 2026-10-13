"""Fast API smoke checks for health, Excel upload validation, and download paths."""

import asyncio
import io
import unittest

from fastapi import HTTPException
from starlette.datastructures import UploadFile

from backend.main import _report_path, _validate_uploads, health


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


if __name__ == "__main__":
    unittest.main()
