"""Mide el tiempo de calcular firmas MinHash en serie, en paralelo y distribuido.

Para tener volumen uso los 1,543 textos de FakeDeS repetidos R veces (con un
sufijo distinto para que no sean identicos). Cada configuracion se mide 3
veces y se reporta la mediana.

Uso:
  python -m datos.medir_paralelismo                  # serie y paralelo
  python -m datos.medir_paralelismo --workers https://w1.onrender.com https://w2.onrender.com --token XXX
"""

import argparse
import json
import os
import statistics
import time
from pathlib import Path

from core import distribuido, paralelo
from datos.entrenar_clasificador import leer

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "reporte" / "tiempos.json"
FIGURA = RAIZ / "reporte" / "figuras" / "tiempos.png"


def corpus(repeticiones: int) -> list[tuple[str, str]]:
    textos = []
    for nombre in ("train.xlsx", "development.xlsx", "test.xlsx"):
        textos += leer(nombre)[0]
    return [(f"{r}-{i}", f"{t} copia {r}") for r in range(repeticiones) for i, t in enumerate(textos)]


def medir(funcion, veces=3) -> float:
    tiempos = []
    for _ in range(veces):
        inicio = time.perf_counter()
        funcion()
        tiempos.append(time.perf_counter() - inicio)
    return statistics.median(tiempos)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repeticiones", type=int, default=4)
    p.add_argument("--procesos", type=int, nargs="*", default=[2, 4])
    p.add_argument("--workers", nargs="*", default=[])
    p.add_argument("--token", default=os.getenv("WORKER_TOKEN", ""))
    args = p.parse_args()

    docs = corpus(args.repeticiones)
    filas = [{"modo": "secuencial", "procesos": 1,
              "segundos": medir(lambda: paralelo.firmas_secuencial(docs))}]
    for n in args.procesos:
        filas.append({"modo": "paralelo", "procesos": n,
                      "segundos": medir(lambda: paralelo.firmas_paralelo(docs, n))})
    if args.workers:
        # Primero despierto a los workers para no medir el arranque en frio.
        distribuido.firmas_distribuido(docs[:4], args.workers, args.token)
        filas.append({"modo": "distribuido", "procesos": len(args.workers),
                      "segundos": medir(lambda: distribuido.firmas_distribuido(docs, args.workers, args.token))})
    base = filas[0]["segundos"]
    for f in filas:
        f["segundos"] = round(f["segundos"], 3)
        f["aceleracion"] = round(base / f["segundos"], 2)
    resultado = {"documentos": len(docs), "nucleos_maquina": os.cpu_count(), "mediciones": filas}
    SALIDA.write_text(json.dumps(resultado, indent=2, ensure_ascii=False))
    print(json.dumps(resultado, indent=2, ensure_ascii=False))

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        etiquetas = [f"{f['modo']}\n({f['procesos']})" for f in filas]
        fig, ax = plt.subplots(figsize=(6, 3.2))
        ax.bar(etiquetas, [f["segundos"] for f in filas], color="#3b6ea5")
        ax.set_ylabel("segundos (mediana de 3)")
        ax.set_title(f"Firmas MinHash de {len(docs)} documentos")
        for i, f in enumerate(filas):
            ax.text(i, f["segundos"], f"x{f['aceleracion']}", ha="center", va="bottom")
        fig.tight_layout()
        FIGURA.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(FIGURA, dpi=150)
        print(f"Figura en {FIGURA}")
    except ImportError:
        print("matplotlib no esta instalado; no genero la figura")


if __name__ == "__main__":
    main()
