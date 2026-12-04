"""Five-request smoke test. Pass each required Excel upload as --file FIELD=PATH."""

from __future__ import annotations

import argparse
import concurrent.futures
import io
import json
import re
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import requests
from openpyxl import load_workbook


def create_sample_files(directory: Path, marker: str) -> dict[str, Path]:
    """Create harmless synthetic Excel inputs using the application's headers."""
    files: dict[str, Path] = {}
    for agency in range(1, 4):
        source = pd.DataFrame([{
            "Asesor": f"Asesor {agency} {marker}", "Origen": "Sala", "Fuente": "7 Piso", "Campaña": "Prueba",
        }])
        citas = pd.DataFrame([{"Asesor": f"Asesor {agency} {marker} - Usuario", "Estatus": "ASISTIO"}])
        demos = pd.DataFrame([{"Asesor": f"Asesor {agency} {marker} - Usuario", "Estatus": "ASISTIO"}])
        for field, frame, startrow in (
            (f"fuentes_{agency}", source, 1),
            (f"citas_{agency}", citas, 4),
            (f"demos_{agency}", demos, 4),
        ):
            path = directory / f"{field}.xlsx"
            frame.to_excel(path, index=False, startrow=startrow)
            files[field] = path
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="RDA Sales base URL")
    parser.add_argument("--brand", choices=("mg", "jetour"), default="mg", help="Brand template to exercise")
    parser.add_argument(
        "--file", action="append", metavar="FIELD=PATH",
        help="Repeat for fields such as fuentes_1, citas_1, demos_1.",
    )
    parser.add_argument("--sample", action="store_true", help="Generate synthetic Excel inputs for an end-to-end smoke test.")
    args = parser.parse_args()
    files: dict[str, Path] = {}
    for item in args.file or []:
        field, separator, raw_path = item.partition("=")
        path = Path(raw_path)
        if not separator or not re.fullmatch(r"(?:fuentes|citas|demos)_[1-9]\d*", field) or not path.is_file():
            parser.error(f"Archivo inválido: {item}")
        files[field] = path
    if args.sample and files:
        parser.error("Usa --sample sin --file para generar archivos sintéticos.")

    if not files and args.sample:
        workspace_output = Path(__file__).resolve().parent.parent / "output"
        workspace_output.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="rda-concurrency-", dir=workspace_output) as temp_dir:
            base = Path(temp_dir)
            batches = []
            markers = []
            for index in range(1, 6):
                marker = f"Solicitud{index}"
                directory = base / marker
                directory.mkdir()
                batches.append(create_sample_files(directory, marker))
                markers.append(marker)
            run_requests(args.url, batches, markers, brand=args.brand)
        return
    if not files:
        parser.error("Especifica --sample o al menos un --file FIELD=PATH.")

    run_requests(args.url, [files] * 5, brand=args.brand)


def run_requests(base_url: str, batches: list[dict[str, Path]], markers: list[str] | None = None, brand: str = "mg") -> None:
    def submit(index: int) -> tuple[str, bytes]:
        with requests.Session() as session:
            files = batches[index - 1]
            agency_ids = sorted({int(field.rsplit("_", 1)[1]) for field in files})
            agencies = [
                {
                    "id": agency_id,
                    "nombre": f"Agencia {agency_id}",
                    "gerentes": [{"nombre": f"Gerente {agency_id}", "inicial": "A"}],
                }
                for agency_id in agency_ids
            ]
            opened = {key: (path.name, path.open("rb"), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") for key, path in files.items()}
            try:
                response = session.post(
                    f"{base_url.rstrip('/')}/process",
                    data={"brand": brand, "agencies": json.dumps(agencies)},
                    files=opened,
                    timeout=300,
                )
            finally:
                for _, handle, _ in opened.values():
                    handle.close()
            response.raise_for_status()
            result = response.json()
            if not result.get("success") or not result.get("download_url"):
                raise RuntimeError(f"Solicitud {index} no devolvió URL de descarga: {result}")
            downloaded = session.get(f"{base_url.rstrip('/')}{result['download_url']}", timeout=120)
            downloaded.raise_for_status()
            content = downloaded.content
            if not zipfile.is_zipfile(io.BytesIO(content)):
                raise RuntimeError(f"La solicitud {index} descargó un archivo Excel inválido")
            if markers:
                workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
                values = {str(cell.value) for sheet in workbook.worksheets for row in sheet.iter_rows() for cell in row if cell.value is not None}
                workbook.close()
                if not any(markers[index - 1] in value for value in values):
                    raise RuntimeError(f"El reporte {index} no contiene el marcador de su propia solicitud")
            return result["download_url"], content

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(submit, range(1, 6)))
    urls = [url for url, _ in results]
    if len(set(urls)) != 5:
        raise RuntimeError("Las cinco solicitudes no recibieron URLs de reporte distintas")
    print("Correcto: cinco solicitudes concurrentes recibieron cinco reportes Excel válidos con URLs únicas.")
    for index, (url, content) in enumerate(results, start=1):
        print(f"Solicitud {index}: {url} ({len(content):,} bytes)")


if __name__ == "__main__":
    main()
