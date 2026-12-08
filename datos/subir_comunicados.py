"""Sube los comunicados de la UADY a la API (local o en Render).

Lee dos fuentes:
1. datos/uady/comunicados.jsonl, que genera scraper_uady.py.
2. datos/uady/manual/*.txt, para comunicados copiados a mano. Formato:
       linea 1: titulo
       linea 2: url (o vacia)
       linea 3: fecha (o vacia)
       resto:   texto del comunicado

Necesita una cuenta con rol verificador (ADMIN_EMAIL / ADMIN_PASSWORD).

Uso:
  python -m datos.subir_comunicados --api https://noticias-api.onrender.com --email admin@... --password ...
"""

import argparse
import getpass
import json
from pathlib import Path

import httpx

CARPETA = Path(__file__).resolve().parent / "uady"


def leer_comunicados() -> list[dict]:
    docs = []
    archivo = CARPETA / "comunicados.jsonl"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            if linea.strip():
                docs.append(json.loads(linea))
    for txt in sorted((CARPETA / "manual").glob("*.txt")):
        lineas = txt.read_text(encoding="utf-8").splitlines()
        if len(lineas) < 4:
            print(f"  omito {txt.name}: necesita titulo, url, fecha y texto")
            continue
        docs.append({"titulo": lineas[0].strip(), "url": lineas[1].strip(),
                     "fecha": lineas[2].strip(), "texto": "\n".join(lineas[3:]).strip(),
                     "fuente": "UADY"})
    return docs


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--api", default="http://localhost:8000")
    p.add_argument("--email", required=True)
    p.add_argument("--password", help="si no se da, se pide sin mostrarla")
    args = p.parse_args()
    password = args.password or getpass.getpass("Contrasena: ")

    docs = leer_comunicados()
    if not docs:
        print("No hay comunicados: corre primero datos.scraper_uady o agrega .txt en datos/uady/manual/")
        return
    # Timeout largo: en Render gratis la API puede tardar ~1 min en despertar.
    with httpx.Client(base_url=args.api, timeout=180) as c:
        r = c.post("/auth/login", data={"username": args.email, "password": password})
        r.raise_for_status()
        cabeceras = {"Authorization": f"Bearer {r.json()['access_token']}"}
        for i in range(0, len(docs), 200):
            r = c.post("/admin/comunicados", json=docs[i:i + 200], headers=cabeceras)
            r.raise_for_status()
            print(r.json())


if __name__ == "__main__":
    main()
