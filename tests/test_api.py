"""Pruebas de la API: autenticacion, autorizacion por rol y flujo completo."""

from fastapi.testclient import TestClient

from app.main import app
from worker.main import app as app_worker


def token(cliente, email, password):
    r = cliente.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_flujo_completo():
    with TestClient(app) as c:
        assert c.get("/salud").json()["estado"] == "ok"

        # registro y validaciones
        assert c.post("/auth/registro", json={"email": "ana@ejemplo.com", "password": "corta"}).status_code == 422
        assert c.post("/auth/registro", json={"email": "ana@ejemplo.com", "password": "contrasena-larga"}).status_code == 201
        assert c.post("/auth/registro", json={"email": "ana@ejemplo.com", "password": "contrasena-larga"}).status_code == 409

        # login incorrecto y sin token
        assert c.post("/auth/login", data={"username": "ana@ejemplo.com", "password": "mala-clave"}).status_code == 401
        assert c.post("/noticias/analizar", json={"texto": "hola"}).status_code == 401
        assert c.post("/noticias/analizar", json={"texto": "hola"},
                      headers={"Authorization": "Bearer no-es-un-token"}).status_code == 401

        usuario = token(c, "ana@ejemplo.com", "contrasena-larga")
        admin = token(c, "verificador@ejemplo.com", "clave-segura-123")

        # un usuario normal no puede cargar comunicados ni etiquetar
        comunicado = [{"titulo": "Becas de transporte",
                       "texto": "Se abre la convocatoria de becas de transporte del 1 al 10 de octubre para estudiantes.",
                       "url": "https://ejemplo.com/becas", "fecha": "2026-09-30"}]
        assert c.post("/admin/comunicados", json=comunicado, headers=usuario).status_code == 403
        assert c.post("/noticias/1/etiqueta", json={"veredicto": "falsa"}, headers=usuario).status_code == 403

        # el verificador si
        r = c.post("/admin/comunicados", json=comunicado, headers=admin)
        assert r.status_code == 201 and r.json()["nuevos"] == 1
        assert c.post("/admin/comunicados", json=comunicado, headers=admin).json()["repetidos"] == 1
        assert c.post("/noticias/1/etiqueta", json={"veredicto": "verdadera"}, headers=admin).status_code == 201
        assert c.post("/noticias/999/etiqueta", json={"veredicto": "verdadera"}, headers=admin).status_code == 404
        assert c.post("/noticias/1/etiqueta", json={"veredicto": "quizas"}, headers=admin).status_code == 422

        # analizar
        r = c.post("/noticias/analizar", headers=usuario,
                   json={"texto": "Becas de transporte del 1 al 25 de octubre para estudiantes"}).json()
        assert r["respaldo_oficial"] == "contradice" and "25" in r["datos_distintos"]
        assert c.post("/noticias/analizar", headers=usuario, json={"texto": ""}).status_code == 422

        # reindexar en paralelo y estadisticas
        r = c.post("/admin/reindexar?modo=paralelo&procesos=2", headers=admin)
        assert r.status_code == 200 and r.json()["documentos"] == 1
        assert c.post("/admin/reindexar?modo=otro", headers=admin).status_code == 422
        e = c.get("/estadisticas", headers=usuario).json()
        assert e["comunicados_indexados"] == 1 and e["consultas_por_respaldo"]["contradice"] == 1

        # encabezados de seguridad
        assert c.get("/").headers["X-Frame-Options"] == "DENY"


def test_worker_exige_token():
    with TestClient(app_worker) as w:
        cuerpo = {"docs": [{"id": "1", "texto": "texto de prueba"}]}
        assert w.post("/firmas", json=cuerpo).status_code == 401
        assert w.post("/firmas", json=cuerpo, headers={"X-Worker-Token": "otro"}).status_code == 401
        r = w.post("/firmas", json=cuerpo, headers={"X-Worker-Token": "token-de-prueba"})
        assert r.status_code == 200 and len(r.json()["firmas"]["1"]) == 128
