"""Funciones para limpiar texto y partirlo en piezas comparables.

Todo el sistema (indice invertido, MinHash y verificador) usa estas mismas
funciones para que una noticia y un comunicado se normalicen igual.
"""

import re
import unicodedata

# Uso una lista corta de palabras vacias porque no aportan al decidir si dos
# textos hablan de lo mismo ("el", "de", "que" aparecen en todo).
PALABRAS_VACIAS = {
    "a", "al", "algo", "ante", "antes", "como", "con", "contra", "cual", "cuando",
    "de", "del", "desde", "donde", "durante", "e", "el", "ella", "ellas", "ellos",
    "en", "entre", "era", "es", "esa", "ese", "eso", "esta", "este", "esto", "fue",
    "ha", "han", "hasta", "hay", "la", "las", "le", "les", "lo", "los", "mas", "me",
    "mi", "muy", "no", "nos", "o", "para", "pero", "por", "que", "se", "segun", "ser",
    "si", "sin", "sobre", "son", "su", "sus", "tambien", "te", "tiene", "todo",
    "todos", "u", "un", "una", "uno", "unos", "unas", "y", "ya", "yo",
}

_NO_ALFANUMERICO = re.compile(r"[^a-z0-9\s]")
_ESPACIOS = re.compile(r"\s+")
# Numeros con separadores de miles o decimales, por ejemplo 1,500 o 3.5,
# y fechas tipo 12/08/2026. Los guardo como texto para compararlos tal cual.
_NUMEROS = re.compile(r"\d+(?:[.,/:]\d+)*")

MESES = {
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
    "septiembre", "setiembre", "octubre", "noviembre", "diciembre",
}


def quitar_acentos(texto: str) -> str:
    # Quito acentos para que "periodo" y "período" cuenten como la misma palabra.
    forma = unicodedata.normalize("NFD", texto)
    return "".join(c for c in forma if unicodedata.category(c) != "Mn")


def normalizar(texto: str) -> str:
    if not texto:
        return ""
    texto = quitar_acentos(texto.lower())
    texto = _NO_ALFANUMERICO.sub(" ", texto)
    return _ESPACIOS.sub(" ", texto).strip()


def tokens(texto: str) -> list[str]:
    """Palabras con contenido, en orden. Texto vacio -> lista vacia."""
    return [p for p in normalizar(texto).split() if p not in PALABRAS_VACIAS]


def shingles(lista_tokens: list[str], k: int = 3) -> set[str]:
    """Fragmentos de k palabras seguidas.

    Si el texto tiene menos de k palabras, uso el texto completo como un solo
    fragmento; asi una noticia de una o dos palabras no queda vacia.
    Complejidad: O(n) fragmentos para n palabras.
    """
    if not lista_tokens:
        return set()
    if len(lista_tokens) < k:
        return {" ".join(lista_tokens)}
    return {" ".join(lista_tokens[i:i + k]) for i in range(len(lista_tokens) - k + 1)}


def datos_clave(texto: str) -> set[str]:
    """Numeros, fechas y meses que menciona el texto.

    Los rumores suelen copiar un comunicado real y cambiar solo una fecha o un
    monto; por eso comparo estos datos por separado.
    """
    texto_normal = quitar_acentos(texto.lower())
    numeros = {n.replace(",", "") for n in _NUMEROS.findall(texto_normal)}
    meses = {p for p in re.findall(r"[a-z]+", texto_normal) if p in MESES}
    return numeros | meses
