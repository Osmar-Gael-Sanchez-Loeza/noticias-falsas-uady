"""Servicio worker: calcula firmas MinHash del bloque de documentos que le manda la API.

Se despliega dos veces (worker 1 y worker 2) para repartir el trabajo.
Solo acepta peticiones con el secreto compartido WORKER_TOKEN.
"""

import hmac
import os

from fastapi import FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field

from core.paralelo import firma_de_texto

app = FastAPI(title="Worker de firmas MinHash", version="1.0")
TOKEN = os.getenv("WORKER_TOKEN", "")


class Doc(BaseModel):
    id: str = Field(max_length=64)
    texto: str = Field(max_length=100000)


class Bloque(BaseModel):
    docs: list[Doc] = Field(max_length=5000)


@app.get("/salud")
def salud():
    return {"estado": "ok", "configurado": bool(TOKEN)}


@app.post("/firmas")
def firmas(bloque: Bloque, x_worker_token: str = Header(default="")):
    # Sin token configurado el worker rechaza todo: prefiero que falle a que
    # cualquiera en internet pueda usarlo para calcular.
    # compare_digest compara en tiempo constante para no filtrar el token
    # por cuanto tarda la respuesta.
    if not TOKEN or not hmac.compare_digest(x_worker_token, TOKEN):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token de worker invalido")
    return {"firmas": {d.id: firma_de_texto(d.texto) for d in bloque.docs}}
