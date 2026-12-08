"""Clasificador de estilo: TF-IDF + regresion logistica (scikit-learn).

Aprende como suelen estar redactadas las noticias falsas en espanol usando el
corpus FakeDeS. Es una senal secundaria: no sabe nada de la UADY, solo del
estilo del texto. La senal principal es el verificador contra comunicados.

Complejidad
- Entrenar: O(n * t) para vectorizar n textos de t palabras, mas las
  iteraciones de la regresion logistica sobre una matriz dispersa.
- Predecir: O(t) para vectorizar un texto + O(v) para el producto con los
  pesos, con v = palabras distintas del texto.
"""

from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from core.texto import normalizar

RUTA_MODELO = Path(__file__).resolve().parent.parent / "modelos" / "clasificador.joblib"


def crear_modelo() -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(preprocessor=normalizar, ngram_range=(1, 2),
                                  min_df=2, max_features=50000, sublinear_tf=True)),
        # class_weight balanced por si las clases no vienen 50/50.
        ("modelo", LogisticRegression(max_iter=2000, class_weight="balanced", C=4.0)),
    ])


def entrenar(textos: list[str], etiquetas: list[int]) -> Pipeline:
    """etiquetas: 1 = falsa, 0 = verdadera."""
    modelo = crear_modelo()
    modelo.fit(textos, etiquetas)
    return modelo


def guardar(modelo: Pipeline, ruta: Path = RUTA_MODELO) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(modelo, ruta)


def cargar(ruta: Path = RUTA_MODELO) -> Pipeline | None:
    # Si todavia no se entrena el modelo, la API sigue funcionando solo con
    # el verificador; no quiero que el servidor se caiga por eso.
    if not ruta.exists():
        return None
    return joblib.load(ruta)


def probabilidad_falsa(modelo: Pipeline | None, contenido: str) -> float | None:
    if modelo is None or not contenido.strip():
        return None
    indice_falsa = list(modelo.classes_).index(1)
    return float(modelo.predict_proba([contenido])[0][indice_falsa])
