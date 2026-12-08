"""Entrena el clasificador de estilo con el corpus FakeDeS y mide su desempeno.

- Entrenamiento: version 1.0 del corpus (train.xlsx + development.xlsx, 971 noticias, 2018).
- Prueba: version 2.0 (test.xlsx, 572 noticias, nov 2020 - mar 2021).

Probar con noticias de otra epoca y otros temas (COVID-19) es mas dificil que
partir un solo corpus al azar, pero se parece mas a lo que pasara con noticias
nuevas de la UADY.

Fuente: https://github.com/jpposadas/FakeNewsCorpusSpanish (licencia CC BY 4.0).

Uso:  python -m datos.entrenar_clasificador
"""

import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

from core import clasificador

CARPETA = Path(__file__).resolve().parent / "fakedes"
SALIDA_METRICAS = Path(__file__).resolve().parent.parent / "reporte" / "metricas_fakedes.json"


def _texto(fila) -> str:
    titulo = fila.get("headline") if isinstance(fila.get("headline"), str) else ""
    cuerpo = fila.get("text") if isinstance(fila.get("text"), str) else ""
    return f"{titulo}\n{cuerpo}".strip()


def _etiqueta(valor) -> int:
    # v1 usa "Fake"/"True"; v2 usa booleanos (False = falsa). 1 = falsa.
    if isinstance(valor, str):
        return 1 if valor.strip().lower() == "fake" else 0
    return 0 if bool(valor) else 1


def leer(nombre: str) -> tuple[list[str], list[int]]:
    tabla = pd.read_excel(CARPETA / nombre)
    tabla.columns = [c.lower() for c in tabla.columns]
    filas = tabla.to_dict("records")
    textos = [_texto(f) for f in filas]
    etiquetas = [_etiqueta(f["category"]) for f in filas]
    return textos, etiquetas


def main() -> None:
    x_train, y_train = [], []
    for nombre in ("train.xlsx", "development.xlsx"):
        x, y = leer(nombre)
        x_train += x
        y_train += y
    x_test, y_test = leer("test.xlsx")

    modelo = clasificador.entrenar(x_train, y_train)
    pred = modelo.predict(x_test)
    metricas = {
        "entrenamiento": len(x_train),
        "prueba": len(x_test),
        "exactitud": round(accuracy_score(y_test, pred), 4),
        "f1_falsas": round(f1_score(y_test, pred, pos_label=1), 4),
        "f1_macro": round(f1_score(y_test, pred, average="macro"), 4),
        # filas = real (verdadera, falsa); columnas = predicho (verdadera, falsa)
        "matriz_confusion": confusion_matrix(y_test, pred, labels=[0, 1]).tolist(),
    }
    clasificador.guardar(modelo)
    SALIDA_METRICAS.parent.mkdir(parents=True, exist_ok=True)
    SALIDA_METRICAS.write_text(json.dumps(metricas, indent=2, ensure_ascii=False))
    print(json.dumps(metricas, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
