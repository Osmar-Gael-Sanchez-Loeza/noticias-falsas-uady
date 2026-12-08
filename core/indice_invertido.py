"""Indice invertido: palabra -> {id de documento: veces que aparece}.

Sirve para encontrar rapido los comunicados que comparten palabras con la
noticia que se consulta, sin recorrer todos los comunicados.

Complejidad
- agregar: O(t) con t = palabras del documento.
- buscar: O(sum |lista(p)| + c log k) con p las palabras de la consulta,
  c los documentos candidatos y k los resultados pedidos. En la practica solo
  se tocan las listas de las palabras consultadas, no toda la coleccion.
- Espacio: O(N) con N = total de palabras de todos los documentos.
"""

import heapq
import math
from collections import Counter, defaultdict


class IndiceInvertido:
    def __init__(self):
        self.listas: dict[str, dict[str, int]] = defaultdict(dict)
        self.longitud: dict[str, int] = {}

    def __len__(self):
        return len(self.longitud)

    def agregar(self, doc_id: str, lista_tokens: list[str]) -> None:
        # Si el documento ya estaba, lo quito antes para no contarlo doble.
        if doc_id in self.longitud:
            self.quitar(doc_id)
        conteo = Counter(lista_tokens)
        for palabra, veces in conteo.items():
            self.listas[palabra][doc_id] = veces
        self.longitud[doc_id] = len(lista_tokens)

    def quitar(self, doc_id: str) -> None:
        for palabra in list(self.listas):
            lista = self.listas[palabra]
            if doc_id in lista:
                del lista[doc_id]
                if not lista:
                    del self.listas[palabra]
        self.longitud.pop(doc_id, None)

    def idf(self, palabra: str) -> float:
        # Una palabra que aparece en pocos documentos dice mas que una comun.
        n = len(self.longitud)
        df = len(self.listas.get(palabra, {}))
        return math.log((n + 1) / (df + 1)) + 1.0

    def buscar(self, lista_tokens: list[str], k: int = 5) -> list[tuple[str, float]]:
        """Regresa hasta k pares (doc_id, puntaje), del mas parecido al menos."""
        if not lista_tokens or not self.longitud or k <= 0:
            return []
        puntajes: dict[str, float] = defaultdict(float)
        for palabra in set(lista_tokens):
            lista = self.listas.get(palabra)
            if not lista:
                continue
            peso = self.idf(palabra)
            for doc_id, veces in lista.items():
                puntajes[doc_id] += veces * peso
        # Divido entre la raiz de la longitud para no premiar solo a los
        # documentos largos, que comparten palabras con casi todo.
        normalizados = (
            (doc_id, p / math.sqrt(self.longitud[doc_id] or 1))
            for doc_id, p in puntajes.items()
        )
        return heapq.nlargest(k, normalizados, key=lambda par: par[1])
