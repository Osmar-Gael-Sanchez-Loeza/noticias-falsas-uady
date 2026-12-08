"""Descarga comunicados de la API oficial de la UADY en paralelo.

Arquitectura de dos etapas:
1. Descarga paralela (multiprocessing + ThreadPoolExecutor por worker) con
   respaldo crudo por pagina en datos/uady/crudo/ para permitir reanudacion
   en caso de interrupcion o limite de peticiones.
2. Limpieza de HTML/entidades y consolidacion en datos/uady/comunicados.jsonl
   con el formato requerido por datos/subir_comunicados.py.

Uso:
  python -m datos.scraper_uady --max 625
  python -m datos.scraper_uady --desde 1 --max 20
  python -m datos.scraper_uady --solo-procesar
"""

import argparse
import html
import json
import multiprocessing
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from bs4 import BeautifulSoup

URL_API = "https://api.uady.mx/api/noticias/20?search=&page={pagina}"
AGENTE = "ProyectoAcademicoMCC-FMAT/1.0 (deteccion de noticias falsas; uso academico)"

DIR_UADY = Path(__file__).resolve().parent / "uady"
DIR_CRUDO = DIR_UADY / "crudo"
SALIDA = DIR_UADY / "comunicados.jsonl"

ETIQUETAS_INLINE = [
    "span", "strong", "b", "i", "em", "u", "a", "font", "small", "sub", "sup", "mark"
]


def archivo_crudo(pagina: int) -> Path:
    return DIR_CRUDO / f"pagina_{pagina:04d}.json"


def descargar_pagina(
    pagina: int,
    sesion: requests.Session,
    espera: float,
    reintentos: int,
    worker_id: int,
) -> tuple[int, str]:
    """Descarga una pagina de la API y guarda el JSON original en disco."""
    destino = archivo_crudo(pagina)
    if destino.exists() and destino.stat().st_size > 0:
        return pagina, "cache"

    url = URL_API.format(pagina=pagina)
    for intento in range(1, reintentos + 1):
        try:
            r = sesion.get(url, timeout=25)
            if r.status_code == 200:
                datos = r.json()
                # Escritura atomica para no dejar archivos truncados si se corta el proceso
                temporal = destino.with_suffix(".tmp")
                temporal.write_text(
                    json.dumps(datos, ensure_ascii=False),
                    encoding="utf-8",
                )
                temporal.replace(destino)
                time.sleep(espera)
                return pagina, "ok"

            if r.status_code in (429, 500, 502, 503, 504):
                pausa = espera * (2 ** intento)
                print(
                    f"[Proceso {worker_id}] HTTP {r.status_code} en pagina {pagina} "
                    f"(intento {intento}/{reintentos}), esperando {pausa:.1f}s..."
                )
                time.sleep(pausa)
                continue

            print(f"[Proceso {worker_id}] HTTP {r.status_code} en pagina {pagina}, omitida.")
            return pagina, f"http_{r.status_code}"

        except (requests.RequestException, ValueError) as e:
            pausa = espera * (2 ** intento)
            print(
                f"[Proceso {worker_id}] Error en pagina {pagina} "
                f"(intento {intento}/{reintentos}): {e}"
            )
            time.sleep(pausa)

    return pagina, "error"


def ejecutar_worker(
    paginas_lote: list[int],
    cola: multiprocessing.Queue,
    worker_id: int,
    hilos: int,
    espera: float,
    reintentos: int,
) -> None:
    """Corre en un proceso (nucleo) independiente con hilos concurrentes."""
    print(
        f"[Proceso {worker_id} | PID {os.getpid()}] "
        f"Iniciando con {len(paginas_lote)} paginas ({hilos} hilos)."
    )
    DIR_CRUDO.mkdir(parents=True, exist_ok=True)

    sesion = requests.Session()
    sesion.headers.update({
        "User-Agent": AGENTE,
        "Accept": "application/json",
    })

    resumen = {"ok": 0, "cache": 0, "errores": []}

    # Concurrencia de E/S dentro de cada proceso (paralelismo por hilos)
    with ThreadPoolExecutor(max_workers=hilos) as ejecutor:
        futuros = {
            ejecutor.submit(descargar_pagina, pag, sesion, espera, reintentos, worker_id): pag
            for pag in paginas_lote
        }
        completadas = 0
        for futuro in as_completed(futuros):
            pagina, estado = futuro.result()
            completadas += 1
            if estado == "ok":
                resumen["ok"] += 1
            elif estado == "cache":
                resumen["cache"] += 1
            else:
                resumen["errores"].append((pagina, estado))

            if completadas % 20 == 0 or completadas == len(paginas_lote):
                print(
                    f"[Proceso {worker_id}] Avance {completadas}/{len(paginas_lote)} "
                    f"(nuevas: {resumen['ok']}, cache: {resumen['cache']}, "
                    f"errores: {len(resumen['errores'])})"
                )

    sesion.close()
    cola.put((worker_id, resumen))


def limpiar_html(crudo: str) -> str:
    """Elimina HTML, estilos de Word/Outlook, entidades y saltos vacios."""
    if not crudo:
        return ""

    texto_html = crudo
    # Si el HTML viene escapado como &lt;p&gt; sin etiquetas reales, se decodifica primero
    if "&lt;" in texto_html and "<" not in texto_html:
        texto_html = html.unescape(texto_html)

    soup = BeautifulSoup(texto_html, "html.parser")
    for basura in soup(["script", "style", "noscript"]):
        basura.decompose()

    for br in soup.find_all("br"):
        br.replace_with("\n")

    # Quita etiquetas en linea sin romper oraciones en saltos artificiales
    for etiqueta in soup.find_all(ETIQUETAS_INLINE):
        etiqueta.unwrap()

    texto_plano = soup.get_text(separator="\n")
    texto_plano = html.unescape(texto_plano).replace("\xa0", " ")

    lineas_limpias = []
    for linea in texto_plano.splitlines():
        linea = re.sub(r"\s+", " ", linea).strip()
        if linea:
            lineas_limpias.append(linea)

    return "\n".join(lineas_limpias)


def convertir_noticia(item: dict) -> dict | None:
    """Convierte un registro crudo de la API al formato de comunicados.jsonl."""
    titulo = re.sub(r"\s+", " ", (item.get("title") or "")).strip()
    descripcion = re.sub(r"\s+", " ", (item.get("description") or "")).strip()
    cuerpo = limpiar_html(item.get("text") or "")

    if not cuerpo:
        cuerpo = descripcion
    elif descripcion and not cuerpo.lower().startswith(descripcion[:40].lower()):
        cuerpo = f"{descripcion}\n{cuerpo}"

    if not titulo or len(cuerpo) < 80:
        return None

    created_at = (item.get("created_at") or "").strip()
    fecha = created_at[:10] if len(created_at) >= 10 else (item.get("date") or "").strip()

    slug = (item.get("url_friendly") or "").strip()
    enlace_externo = (item.get("link") or "").strip()
    if str(item.get("is_link")) == "1" and enlace_externo:
        url = enlace_externo
    elif slug:
        url = f"https://comunicacion.uady.mx/noticias/{slug}"
    else:
        url = f"https://comunicacion.uady.mx/noticias/{item.get('id', '')}"

    return {
        "titulo": titulo[:500],
        "texto": cuerpo,
        "url": url,
        "fecha": fecha[:40],
        "fuente": "UADY",
    }


def procesar_archivo_crudo(ruta_archivo: Path) -> list[tuple[int, dict]]:
    """Lee un JSON crudo y devuelve pares (id_noticia, documento_limpio)."""
    try:
        contenido = json.loads(ruta_archivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []

    resultados = []
    for item in contenido.get("data", []):
        if not isinstance(item, dict) or item.get("deleted_at") is not None:
            continue
        doc = convertir_noticia(item)
        if doc:
            nid = item.get("id")
            resultados.append((nid if nid is not None else hash(doc["url"]), doc))
    return resultados


def procesar_todos_los_crudos(num_procesos: int) -> list[dict]:
    """Procesa y limpia en paralelo todos los JSON guardados en datos/uady/crudo/."""
    archivos = sorted(DIR_CRUDO.glob("pagina_*.json"))
    if not archivos:
        print(f"No se encontraron archivos crudos en {DIR_CRUDO}")
        return []

    print(f"\nLimpiando {len(archivos)} paginas crudas usando {num_procesos} procesos...")
    with multiprocessing.Pool(processes=num_procesos) as pool:
        lotes_limpios = pool.map(procesar_archivo_crudo, archivos)

    vistos = set()
    documentos = []
    for lote in lotes_limpios:
        for nid, doc in lote:
            if nid not in vistos:
                vistos.add(nid)
                documentos.append(doc)

    return documentos


def descargar_en_paralelo(
    desde: int,
    hasta: int,
    num_procesos: int,
    hilos: int,
    espera: float,
    reintentos: int,
) -> None:
    paginas = list(range(desde, hasta + 1))
    num_procesos = max(1, min(num_procesos, len(paginas)))

    # Reparto equitativo (round-robin) entre procesos
    lotes = [paginas[i::num_procesos] for i in range(num_procesos)]

    cola = multiprocessing.Queue()
    procesos = []

    for i, lote in enumerate(lotes):
        p = multiprocessing.Process(
            target=ejecutar_worker,
            args=(lote, cola, i + 1, hilos, espera, reintentos),
        )
        procesos.append(p)
        p.start()

    total_ok = 0
    total_cache = 0
    todos_errores = []

    for _ in range(num_procesos):
        _, resumen = cola.get()
        total_ok += resumen["ok"]
        total_cache += resumen["cache"]
        todos_errores.extend(resumen["errores"])

    for p in procesos:
        p.join()

    print(
        f"\nDescarga finalizada -> Nuevas: {total_ok} | Desde cache: {total_cache} | "
        f"Errores: {len(todos_errores)}"
    )
    if todos_errores:
        muestra = sorted(todos_errores)[:15]
        print(f"Paginas con error (primeras 15): {muestra}")


def main():
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--desde", type=int, default=1, help="pagina inicial (default: 1)")
    p.add_argument("--max", type=int, default=625, help="pagina final a consultar (default: 625)")
    p.add_argument(
        "--procesos",
        type=int,
        default=min(4, os.cpu_count() or 2),
        help="numero de procesos paralelos (default: min(4, nucleos))",
    )
    p.add_argument(
        "--hilos",
        type=int,
        default=2,
        help="hilos concurrentes por proceso (default: 2)",
    )
    p.add_argument(
        "--espera",
        type=float,
        default=0.6,
        help="pausa en segundos por hilo tras cada peticion (default: 0.6)",
    )
    p.add_argument(
        "--reintentos",
        type=int,
        default=3,
        help="reintentos por pagina ante HTTP 429/5xx o error de red (default: 3)",
    )
    p.add_argument(
        "--solo-procesar",
        action="store_true",
        help="omite la descarga y solo limpia lo guardado en datos/uady/crudo/",
    )
    args = p.parse_args()

    if not args.solo_procesar:
        descargar_en_paralelo(
            desde=args.desde,
            hasta=args.max,
            num_procesos=args.procesos,
            hilos=args.hilos,
            espera=args.espera,
            reintentos=args.reintentos,
        )

    docs = procesar_todos_los_crudos(args.procesos)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    with SALIDA.open("w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")

    print(f">>>> {len(docs)} comunicados limpios guardados en {SALIDA} <<<<")


if __name__ == "__main__":
    main()