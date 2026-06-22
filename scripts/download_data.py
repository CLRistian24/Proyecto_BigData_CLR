#!/usr/bin/env python3
"""
Descarga los archivos NetCDF (.nc) del dataset:

    "Global 0.25 deg daily observed and counterfactual fire weather index
     (1979-2024)" - Abatzoglou, Yin, Jones, Cullen, Sadegh, Wang, Liu (2026)
     Dryad. https://doi.org/10.5061/dryad.cfxpnvxkp

Lee las URLs desde data/manifest_observed.csv y data/manifest_counterfactual.csv
y descarga cada archivo .nc a data/raw/.

Uso:
    python scripts/download_data.py
    python scripts/download_data.py --only observed
    python scripts/download_data.py --years 1979 1980 1981
    python scripts/download_data.py --raw-dir /ruta/alterna

Notas:
- El dataset completo pesa ~10 GB. Asegurate de tener espacio y una conexion
  estable; el script reintenta y permite reanudar (omite archivos que ya
  existen y tienen un tamano razonable).
- Si Dryad bloquea descargas automatizadas desde tu red (CDN/anti-bot),
  descarga manualmente desde la pagina del dataset:
  https://datadryad.org/dataset/doi:10.5061/dryad.cfxpnvxkp
  y coloca los .nc directamente en data/raw/.
"""
import argparse
import csv
import os
import sys
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)

MIN_EXPECTED_BYTES = 50 * 1024 * 1024  # ~50 MB; los .nc reales pesan 100-115 MB


def read_manifest(path):
    rows = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            row["year"] = int(row["year"])
            rows.append(row)
    return rows


def download_one(url, dest_path, retries=3, timeout=120):
    if os.path.exists(dest_path) and os.path.getsize(dest_path) > MIN_EXPECTED_BYTES:
        print(f"  [skip] ya existe: {dest_path}")
        return True

    for attempt in range(1, retries + 1):
        try:
            with requests.get(url, stream=True, timeout=timeout) as r:
                r.raise_for_status()
                tmp_path = dest_path + ".part"
                with open(tmp_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            f.write(chunk)
                os.replace(tmp_path, dest_path)
            size_mb = os.path.getsize(dest_path) / (1024 * 1024)
            print(f"  [ok] {os.path.basename(dest_path)} ({size_mb:.1f} MB)")
            return True
        except Exception as exc:
            print(f"  [intento {attempt}/{retries}] error descargando {url}: {exc}")
            time.sleep(3 * attempt)
    print(f"  [FALLO] no se pudo descargar {url}")
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", default=os.path.join(PROJECT_ROOT, "data", "raw"))
    parser.add_argument("--only", choices=["observed", "counterfactual", "all"], default="all")
    parser.add_argument("--years", type=int, nargs="*", default=None,
                         help="Limitar la descarga a anios especificos, ej: --years 1979 1980")
    args = parser.parse_args()

    os.makedirs(args.raw_dir, exist_ok=True)

    manifests = []
    if args.only in ("observed", "all"):
        manifests.append(os.path.join(PROJECT_ROOT, "data", "manifest_observed.csv"))
    if args.only in ("counterfactual", "all"):
        manifests.append(os.path.join(PROJECT_ROOT, "data", "manifest_counterfactual.csv"))

    total, ok = 0, 0
    for manifest_path in manifests:
        print(f"\n== Procesando manifiesto: {os.path.basename(manifest_path)} ==")
        rows = read_manifest(manifest_path)
        if args.years:
            rows = [r for r in rows if r["year"] in args.years]
        for row in rows:
            total += 1
            dest_path = os.path.join(args.raw_dir, row["filename"])
            print(f"-> {row['filename']} ({row['year']})")
            if download_one(row["url"], dest_path):
                ok += 1

    print(f"\nDescarga finalizada: {ok}/{total} archivos disponibles en {args.raw_dir}")
    if ok < total:
        sys.exit(1)


if __name__ == "__main__":
    main()
