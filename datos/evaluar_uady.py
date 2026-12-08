"""Evalua el verificador con un conjunto de prueba de noticias sobre la UADY.

Como no existe un conjunto publico de noticias falsas sobre la UADY, el
conjunto de prueba se arma asi (y en el reporte se dice explicitamente):
- Verdaderas: un fragmento (primeras oraciones) de cada comunicado real.
- Falsas sinteticas: el mismo fragmento con numeros, fechas o meses cambiados,
  que es la forma mas comun de un rumor que imita a un comunicado.
- Falsas reales (opcional): rumores que la UADY desmintio, escritos a mano en
  datos/uady/rumores.jsonl con el formato {"texto": "...", "etiqueta": "falsa"}.

Uso:  python -m datos.evaluar_uady
"""

import json
import random
import re
from pathlib import Path

from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

from core import clasificador
from core.verificador import Verificador
from datos.subir_comunicados import leer_comunicados

CARPETA = Path(__file__).resolve().parent / "uady"
SALIDA = Path(__file__).resolve().parent.parent / "reporte" / "metricas_uady.json"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


def fragmento(texto: str, oraciones: int = 2) -> str:
    partes = re.split(r"(?<=[.!?])\s+", texto.strip())
    return " ".join(partes[:oraciones])


def alterar(texto: str, azar: random.Random) -> str | None:
    """Cambia numeros y meses. Regresa None si no hay nada que cambiar."""
    cambiado = re.sub(r"\b\d{1,4}\b", lambda m: str(int(m.group()) + azar.randint(1, 9)), texto)
    for mes in MESES:
        if re.search(rf"\b{mes}\b", cambiado, re.IGNORECASE):
            otro = azar.choice([m for m in MESES if m != mes])
            cambiado = re.sub(rf"\b{mes}\b", otro, cambiado, flags=re.IGNORECASE)
            break
    return cambiado if cambiado != texto else None


def main():
    comunicados = leer_comunicados()
    if not comunicados:
        print("No hay comunicados en datos/uady/. Corre primero datos.scraper_uady.")
        return
    v = Verificador(clasificador.cargar())
    for i, c in enumerate(comunicados):
        v.agregar(i, c["titulo"], c["texto"], c.get("url", ""), c.get("fecha", ""))

    azar = random.Random(8)
    casos = []
    for c in comunicados:
        frag = fragmento(c["texto"])
        casos.append((frag, 0))
        falso = alterar(frag, azar)
        if falso:
            casos.append((falso, 1))
    rumores = CARPETA / "rumores.jsonl"
    if rumores.exists():
        for linea in rumores.read_text(encoding="utf-8").splitlines():
            if linea.strip():
                r = json.loads(linea)
                casos.append((r["texto"], 1 if r["etiqueta"] == "falsa" else 0))

    y = [e for _, e in casos]
    pred = [1 if v.analizar(t)["probabilidad_falsa"] >= 0.5 else 0 for t, _ in casos]
    metricas = {
        "comunicados_indexados": len(v),
        "casos": len(casos),
        "falsos_en_prueba": sum(y),
        "exactitud": round(accuracy_score(y, pred), 4),
        "f1_falsas": round(f1_score(y, pred, pos_label=1, zero_division=0), 4),
        "matriz_confusion": confusion_matrix(y, pred, labels=[0, 1]).tolist(),
    }
    SALIDA.write_text(json.dumps(metricas, indent=2, ensure_ascii=False))
    print(json.dumps(metricas, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
