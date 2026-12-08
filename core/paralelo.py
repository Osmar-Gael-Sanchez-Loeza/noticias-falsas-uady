"""Calculo de firmas MinHash en serie y en paralelo (varios procesos).

Calcular las firmas es la parte pesada al construir el indice. Cada firma es
independiente de las demas, asi que el trabajo se reparte sin coordinacion:
es un problema "vergonzosamente paralelo".

Uso procesos y no hilos porque en Python normal el GIL deja correr un solo
hilo de Python a la vez, y este calculo usa CPU, no espera red ni disco.

Complejidad: O(D * S * K / p) con D documentos, S fragmentos por documento,
K funciones hash y p procesos, mas el costo de enviar los textos a cada proceso.
"""

from multiprocessing import Pool

from core import minhash, texto


def firma_de_texto(contenido: str) -> list[int]:
    fragmentos = texto.shingles(texto.tokens(contenido))
    return [int(v) for v in minhash.firma(fragmentos)]


def _firmas_de_bloque(bloque: list[tuple[str, str]]) -> list[tuple[str, list[int]]]:
    return [(doc_id, firma_de_texto(contenido)) for doc_id, contenido in bloque]


def partir(elementos: list, partes: int) -> list[list]:
    """Divide en 'partes' bloques de tamano casi igual, sin bloques vacios."""
    if partes <= 0:
        raise ValueError("partes debe ser mayor que cero")
    if not elementos:
        return []
    partes = min(partes, len(elementos))
    tam, sobra = divmod(len(elementos), partes)
    bloques, inicio = [], 0
    for i in range(partes):
        fin = inicio + tam + (1 if i < sobra else 0)
        bloques.append(elementos[inicio:fin])
        inicio = fin
    return bloques


def firmas_secuencial(docs: list[tuple[str, str]]) -> dict[str, list[int]]:
    return dict(_firmas_de_bloque(docs))


def firmas_paralelo(docs: list[tuple[str, str]], procesos: int = 2) -> dict[str, list[int]]:
    if procesos <= 1 or len(docs) < 2:
        return firmas_secuencial(docs)
    # Hago mas bloques que procesos para que ninguno se quede sin trabajo
    # mientras otro termina un bloque grande.
    bloques = partir(docs, procesos * 4)
    resultado: dict[str, list[int]] = {}
    with Pool(processes=procesos) as pool:
        for parcial in pool.imap_unordered(_firmas_de_bloque, bloques):
            resultado.update(parcial)
    return resultado
