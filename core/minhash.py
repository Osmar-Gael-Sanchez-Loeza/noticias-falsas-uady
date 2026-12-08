"""MinHash y LSH (locality-sensitive hashing) programados a mano.

Idea: convierto cada texto en un conjunto de fragmentos (shingles) y luego en
una firma de K numeros. La fraccion de posiciones iguales entre dos firmas
estima la similitud de Jaccard entre los dos conjuntos.

LSH parte la firma en BANDAS de FILAS numeros. Dos textos se vuelven
candidatos si coinciden completa al menos una banda. Asi no comparo cada
noticia contra todos los comunicados, que costaria O(n) por consulta y O(n^2)
para encontrar todos los pares.

Complejidad
- firma: O(S * K) con S = fragmentos del texto y K = 128 funciones hash.
- lsh.agregar: O(BANDAS).
- lsh.candidatos: O(BANDAS + c) con c = candidatos devueltos.
- Espacio: O(n * K) para n documentos.

Las funciones hash son h(x) = (a*x + b) mod P con P = 2^31 - 1. Elegi ese
primo para que a*x quepa en un entero de 64 bits sin desbordarse.
"""

import hashlib
from collections import defaultdict

import numpy as np

P = (1 << 31) - 1
K = 128
BANDAS = 32
FILAS = K // BANDAS  # 4 filas por banda -> umbral aproximado (1/32)^(1/4) = 0.42

# Semilla fija: todos los procesos y todos los workers deben usar las mismas
# funciones hash, o sus firmas no serian comparables.
_generador = np.random.default_rng(20261208)
A = _generador.integers(1, P, size=K, dtype=np.uint64)
B = _generador.integers(0, P, size=K, dtype=np.uint64)


def hash_fragmento(fragmento: str) -> int:
    # Uso blake2b y no hash() de Python porque hash() cambia entre procesos.
    digest = hashlib.blake2b(fragmento.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % P


def firma(fragmentos: set[str]) -> np.ndarray:
    """Firma MinHash de K enteros. Un conjunto vacio da una firma de puros P."""
    if not fragmentos:
        return np.full(K, P, dtype=np.uint64)
    x = np.fromiter((hash_fragmento(f) for f in fragmentos), dtype=np.uint64)
    valores = (A[:, None] * x[None, :] + B[:, None]) % P
    return valores.min(axis=1)


def similitud_estimada(f1: np.ndarray, f2: np.ndarray) -> float:
    return float(np.mean(f1 == f2))


def jaccard(c1: set, c2: set) -> float:
    if not c1 and not c2:
        return 0.0
    return len(c1 & c2) / len(c1 | c2)


class LSH:
    def __init__(self, bandas: int = BANDAS, filas: int = FILAS):
        if bandas * filas != K:
            raise ValueError("bandas * filas debe ser igual a K")
        self.bandas = bandas
        self.filas = filas
        self.cubetas: list[dict[tuple, set]] = [defaultdict(set) for _ in range(bandas)]

    def _llaves(self, f: np.ndarray):
        for i in range(self.bandas):
            yield i, tuple(int(v) for v in f[i * self.filas:(i + 1) * self.filas])

    def agregar(self, doc_id: str, f: np.ndarray) -> None:
        for i, llave in self._llaves(f):
            self.cubetas[i][llave].add(doc_id)

    def candidatos(self, f: np.ndarray) -> set[str]:
        encontrados: set[str] = set()
        # Una firma vacia (puros P) coincidiria con cualquier otro texto vacio,
        # asi que no la busco.
        if np.all(f == P):
            return encontrados
        for i, llave in self._llaves(f):
            encontrados |= self.cubetas[i].get(llave, set())
        return encontrados
