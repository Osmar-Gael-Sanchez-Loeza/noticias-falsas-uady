"""Pruebas de las estructuras de datos, con casos frontera."""

import numpy as np

from core import minhash, paralelo, texto
from core.indice_invertido import IndiceInvertido

# Textos sinteticos para las pruebas (no son comunicados reales).
DOC_A = "La universidad suspende clases presenciales el lunes por lluvias intensas en Merida"
DOC_B = "Abre la convocatoria de becas de transporte para estudiantes de licenciatura"


# ---------- texto ----------

def test_texto_vacio():
    assert texto.tokens("") == []
    assert texto.shingles([]) == set()


def test_una_palabra_da_un_fragmento():
    assert texto.shingles(["becas"]) == {"becas"}


def test_quita_acentos_y_palabras_vacias():
    assert texto.tokens("La Período de Inscripción") == ["periodo", "inscripcion"]


def test_datos_clave():
    assert texto.datos_clave("El 15 de agosto de 2026 cuesta $1,500") == {"15", "agosto", "2026", "1500"}


# ---------- indice invertido ----------

def test_indice_vacio():
    assert IndiceInvertido().buscar(["becas"]) == []


def test_indice_consulta_vacia():
    i = IndiceInvertido()
    i.agregar("a", texto.tokens(DOC_A))
    assert i.buscar([]) == []


def test_indice_un_documento():
    i = IndiceInvertido()
    i.agregar("a", texto.tokens(DOC_A))
    assert i.buscar(texto.tokens("suspende clases"))[0][0] == "a"


def test_indice_ordena_por_relevancia():
    i = IndiceInvertido()
    i.agregar("a", texto.tokens(DOC_A))
    i.agregar("b", texto.tokens(DOC_B))
    assert [d for d, _ in i.buscar(texto.tokens("convocatoria becas transporte"))][0] == "b"


def test_indice_reemplaza_documento():
    i = IndiceInvertido()
    i.agregar("a", texto.tokens(DOC_A))
    i.agregar("a", texto.tokens(DOC_B))
    assert len(i) == 1
    assert i.buscar(texto.tokens("lluvias")) == []


# ---------- MinHash y LSH ----------

def test_firma_identica_para_texto_igual():
    f = minhash.firma(texto.shingles(texto.tokens(DOC_A)))
    g = minhash.firma(texto.shingles(texto.tokens(DOC_A)))
    assert minhash.similitud_estimada(f, g) == 1.0


def test_firma_vacia():
    f = minhash.firma(set())
    assert f.shape == (minhash.K,) and np.all(f == minhash.P)


def test_estimacion_cercana_a_jaccard():
    a = texto.shingles(texto.tokens(DOC_A))
    b = texto.shingles(texto.tokens(DOC_A + " y en Progreso"))
    real = minhash.jaccard(a, b)
    estimada = minhash.similitud_estimada(minhash.firma(a), minhash.firma(b))
    # Con K = 128 el error tipico es de 1/sqrt(128), unos 0.09.
    assert abs(real - estimada) < 0.2


def test_lsh_encuentra_casi_duplicado_y_no_el_otro():
    lsh = minhash.LSH()
    lsh.agregar("a", minhash.firma(texto.shingles(texto.tokens(DOC_A))))
    lsh.agregar("b", minhash.firma(texto.shingles(texto.tokens(DOC_B))))
    consulta = minhash.firma(texto.shingles(texto.tokens(DOC_A)))
    assert lsh.candidatos(consulta) == {"a"}


def test_lsh_firma_vacia_sin_candidatos():
    lsh = minhash.LSH()
    lsh.agregar("a", minhash.firma(set()))
    assert lsh.candidatos(minhash.firma(set())) == set()


# ---------- paralelo ----------

def test_partir_casos_frontera():
    assert paralelo.partir([], 3) == []
    assert paralelo.partir([1], 3) == [[1]]
    assert paralelo.partir([1, 2, 3, 4, 5], 2) == [[1, 2, 3], [4, 5]]
    # el ultimo elemento no se pierde
    assert sum(paralelo.partir(list(range(10)), 3), []) == list(range(10))


def test_paralelo_igual_a_secuencial():
    docs = [(str(i), f"{DOC_A} numero {i}") for i in range(20)]
    assert paralelo.firmas_paralelo(docs, 2) == paralelo.firmas_secuencial(docs)
