"""Verifica una noticia contra los comunicados oficiales de la UADY.

Pasos para una consulta:
1. Normalizo el texto y saco sus palabras, fragmentos y firma MinHash.
2. Junto candidatos de dos fuentes: LSH (textos casi iguales) e indice
   invertido (textos que comparten palabras poco comunes, por si el rumor
   esta redactado distinto).
3. A cada candidato le calculo una similitud exacta y me quedo con el mejor.
4. Comparo numeros, fechas y meses: un rumor tipico copia un comunicado real
   y le cambia una fecha o un monto.
5. Combino el resultado con la probabilidad del clasificador de estilo.

Complejidad de una consulta: O(S*K) para la firma + O(BANDAS) para LSH +
O(sum de listas del indice) + O(c * S) para comparar c candidatos.
"""

from dataclasses import dataclass, field

import numpy as np

from core import clasificador, minhash, texto
from core.indice_invertido import IndiceInvertido

# Umbrales elegidos a mano; se ajustan con datos/evaluar_uady.py.
UMBRAL_RESPALDO = 0.55
UMBRAL_PARECIDO = 0.30


@dataclass
class Documento:
    id: str
    titulo: str
    contenido: str
    url: str = ""
    fecha: str = ""
    palabras: set = field(default_factory=set)
    fragmentos: set = field(default_factory=set)
    datos: set = field(default_factory=set)


def similitud(consulta_palabras, consulta_fragmentos, doc: Documento) -> float:
    """Maximo entre Jaccard de fragmentos y contencion de palabras.

    La contencion |Q interseccion D| / |Q| sirve cuando la consulta es un
    rumor corto y el comunicado es largo: Jaccard daria un numero bajo aunque
    todo lo que dice el rumor este en el comunicado.
    """
    jac = minhash.jaccard(consulta_fragmentos, doc.fragmentos)
    contencion = (len(consulta_palabras & doc.palabras) / len(consulta_palabras)
                  if consulta_palabras else 0.0)
    return max(jac, contencion)


class Verificador:
    def __init__(self, modelo=None):
        self.modelo = modelo
        self.docs: dict[str, Documento] = {}
        self.indice = IndiceInvertido()
        self.lsh = minhash.LSH()

    def __len__(self):
        return len(self.docs)

    def agregar(self, doc_id, titulo, contenido, url="", fecha="", firma=None):
        completo = f"{titulo}\n{contenido}"
        lista = texto.tokens(completo)
        frag = texto.shingles(lista)
        doc = Documento(str(doc_id), titulo, contenido, url, fecha,
                        set(lista), frag, texto.datos_clave(completo))
        self.docs[doc.id] = doc
        self.indice.agregar(doc.id, lista)
        f = np.array(firma, dtype=np.uint64) if firma is not None else minhash.firma(frag)
        self.lsh.agregar(doc.id, f)

    def similares(self, contenido: str, k: int = 3) -> list[dict]:
        lista = texto.tokens(contenido)
        if not lista or not self.docs:
            return []
        palabras, frag = set(lista), texto.shingles(lista)
        candidatos = self.lsh.candidatos(minhash.firma(frag))
        candidatos |= {d for d, _ in self.indice.buscar(lista, k=10)}
        puntuados = sorted(
            ((similitud(palabras, frag, self.docs[d]), self.docs[d]) for d in candidatos),
            key=lambda par: par[0], reverse=True,
        )[:k]
        return [{"id": d.id, "titulo": d.titulo, "url": d.url, "fecha": d.fecha,
                 "similitud": round(s, 3)} for s, d in puntuados]

    def analizar(self, contenido: str) -> dict:
        mejores = self.similares(contenido, k=3)
        p_estilo = clasificador.probabilidad_falsa(self.modelo, contenido)
        estilo = p_estilo if p_estilo is not None else 0.5

        respaldo, diferencias = "sin_respaldo", []
        if mejores:
            mejor = mejores[0]
            datos_consulta = texto.datos_clave(contenido)
            diferencias = sorted(datos_consulta - self.docs[mejor["id"]].datos)
            if mejor["similitud"] >= UMBRAL_RESPALDO and not diferencias:
                respaldo = "respaldada"
            elif mejor["similitud"] >= UMBRAL_PARECIDO and diferencias:
                respaldo = "contradice"
            elif mejor["similitud"] >= UMBRAL_PARECIDO:
                respaldo = "parcial"

        # Combinacion: el respaldo oficial pesa mas que el estilo.
        if respaldo == "respaldada":
            prob = 0.1 * estilo
        elif respaldo == "contradice":
            prob = max(0.8, estilo)
        elif respaldo == "parcial":
            prob = 0.25 + 0.5 * estilo
        else:
            prob = 0.5 + 0.4 * estilo

        if prob >= 0.6:
            etiqueta = "probablemente_falsa"
        elif prob <= 0.3:
            etiqueta = "probablemente_verdadera"
        else:
            etiqueta = "dudosa"

        return {
            "respaldo_oficial": respaldo,
            "probabilidad_falsa": round(prob, 3),
            "probabilidad_estilo": None if p_estilo is None else round(p_estilo, 3),
            "etiqueta": etiqueta,
            "datos_distintos": diferencias,
            "comunicados_parecidos": mejores,
        }
