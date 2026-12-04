"""Checks that current CRM exports map to the processor's internal column names."""

import unittest

import pandas as pd

from backend.procesador import (
    CITA_APV,
    CITA_ESTATUS,
    DEMO_APV,
    DEMO_ESTATUS,
    FUENTE_APV,
    FUENTE_FUENTE,
    FUENTE_ORIGEN,
    TIPO_CITAS,
    TIPO_DEMOS,
    TIPO_FUENTES,
    _adaptar_encabezados,
    _obtener_gerente,
)


class CurrentExportHeaderTests(unittest.TestCase):
    def test_sources_uses_lead_block_after_repeated_demo_columns(self):
        frame = pd.DataFrame([[
            "Demo asesor equivocado", "Demo origen", "Lead asesor correcto",
            "7 Piso", "Sala",
        ]], columns=["Asesor", "Origen", "Asesor.4", "Fuente", "Origen.5"])
        adapted = _adaptar_encabezados(frame, TIPO_FUENTES)
        self.assertEqual(adapted.loc[0, FUENTE_APV], "Lead asesor correcto")
        self.assertEqual(adapted.loc[0, FUENTE_FUENTE], "7 Piso")
        self.assertEqual(adapted.loc[0, FUENTE_ORIGEN], "Sala")

    def test_citas_attributes_to_seller_and_handles_accents(self):
        frame = pd.DataFrame([[
            "Cliente", "APV Vendedor", "APV Cita", "ASISTIO",
        ]], columns=["Nombre del Cliente", "Asesor Vendedor", "Asesor Cita", "Estatus"])
        adapted = _adaptar_encabezados(frame, TIPO_CITAS)
        self.assertEqual(adapted.loc[0, CITA_APV], "APV Vendedor")
        self.assertEqual(adapted.loc[0, CITA_ESTATUS], "ASISTIO")

    def test_demo_header_is_compatible(self):
        frame = pd.DataFrame([["APV Demo", "ASISTIO"]], columns=["Asesor", "Estatus"])
        adapted = _adaptar_encabezados(frame, TIPO_DEMOS)
        self.assertEqual(adapted.loc[0, DEMO_APV], "APV Demo")
        self.assertEqual(adapted.loc[0, DEMO_ESTATUS], "ASISTIO")

    def test_single_manager_is_assigned_regardless_of_advisor_initial(self):
        managers = {3: [{"nombre": "Karina Montes", "inicial": "K"}]}
        self.assertEqual(_obtener_gerente("Asesor sin inicial K", 3, managers), "Karina Montes")

    def test_multiple_managers_still_match_the_advisor_initial(self):
        managers = {1: [
            {"nombre": "Karina", "inicial": "K"},
            {"nombre": "Cindy", "inicial": "C"},
        ]}
        self.assertEqual(_obtener_gerente("C Vendedor", 1, managers), "Cindy")
        self.assertEqual(_obtener_gerente("X Vendedor", 1, managers), "")


if __name__ == "__main__":
    unittest.main()
