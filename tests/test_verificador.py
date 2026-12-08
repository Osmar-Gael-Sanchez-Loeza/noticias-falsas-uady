"""Pruebas del verificador con comunicados SINTETICOS (no son textos de la UADY)."""

from core.verificador import Verificador

COMUNICADO = ("Suspension de clases por condiciones climaticas",
              "La universidad informa que se suspenden las clases presenciales el lunes 15 de "
              "septiembre en todas sus dependencias de Merida debido a las lluvias intensas. "
              "Las actividades se reanudaran el martes 16 de septiembre.")


def verificador_con_un_comunicado():
    v = Verificador(modelo=None)
    v.agregar(1, *COMUNICADO, url="https://ejemplo.com/1", fecha="2026-09-14")
    return v


def test_sin_comunicados():
    r = Verificador().analizar("Cualquier texto")
    assert r["respaldo_oficial"] == "sin_respaldo"
    assert r["comunicados_parecidos"] == []


def test_texto_vacio():
    r = verificador_con_un_comunicado().analizar("   ")
    assert r["respaldo_oficial"] == "sin_respaldo"


def test_copia_fiel_respaldada():
    r = verificador_con_un_comunicado().analizar(COMUNICADO[1])
    assert r["respaldo_oficial"] == "respaldada"
    assert r["etiqueta"] == "probablemente_verdadera"


def test_rumor_corto_respaldado():
    r = verificador_con_un_comunicado().analizar("Se suspenden las clases presenciales el lunes 15 de septiembre por lluvias")
    assert r["respaldo_oficial"] == "respaldada"


def test_fecha_cambiada_contradice():
    alterado = COMUNICADO[1].replace("lunes 15", "lunes 22").replace("martes 16", "martes 23")
    r = verificador_con_un_comunicado().analizar(alterado)
    assert r["respaldo_oficial"] == "contradice"
    assert "22" in r["datos_distintos"]
    assert r["etiqueta"] == "probablemente_falsa"


def test_tema_sin_relacion():
    r = verificador_con_un_comunicado().analizar("La universidad regalara computadoras a todos los alumnos")
    assert r["respaldo_oficial"] in ("sin_respaldo", "parcial")
    assert r["probabilidad_falsa"] >= 0.25
