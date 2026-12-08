"""API REST del detector de noticias falsas sobre la UADY (FastAPI).

Documentacion interactiva automatica en /docs.
"""

import hashlib
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app import config, db, seguridad
from app.almacen import crear_almacen
from core import clasificador, distribuido, paralelo
from core.verificador import Verificador

CARPETA_WEB = Path(__file__).resolve().parent.parent / "web"


class Estado:
    """Lo que vive en memoria mientras corre el servidor."""
    verificador: Verificador = Verificador()
    almacen = None
    modelo = None


estado = Estado()


# ---------- arranque ----------

def sembrar_admin() -> None:
    # El primer verificador se crea con variables de entorno, no con un
    # usuario y contrasena fijos en el codigo.
    if not (config.ADMIN_EMAIL and config.ADMIN_PASSWORD):
        return
    with db.motor.begin() as con:
        existe = con.execute(select(db.usuarios.c.id).where(
            db.usuarios.c.email == config.ADMIN_EMAIL.lower())).first()
        if existe is None:
            con.execute(db.usuarios.insert().values(
                email=config.ADMIN_EMAIL.lower(),
                hash_password=seguridad.hash_password(config.ADMIN_PASSWORD),
                rol="verificador"))


def comunicados_oficiales() -> list[dict]:
    textos = estado.almacen.todos()
    consulta = (select(db.noticias).join(db.fuentes, db.noticias.c.fuente_id == db.fuentes.c.id)
                .where(db.fuentes.c.oficial == 1))
    with db.motor.connect() as con:
        filas = con.execute(consulta).all()
    return [{"id": f.id, "titulo": f.titulo, "url": f.url, "fecha": f.fecha,
             "texto": textos.get(f.id, {}).get("texto", "")} for f in filas]


def construir_verificador(firmas: dict | None = None) -> Verificador:
    nuevo = Verificador(estado.modelo)
    for c in comunicados_oficiales():
        nuevo.agregar(c["id"], c["titulo"], c["texto"], c["url"], c["fecha"],
                      firma=(firmas or {}).get(str(c["id"])))
    return nuevo


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    db.crear_tablas()
    sembrar_admin()
    estado.almacen = crear_almacen()
    estado.modelo = clasificador.cargar()
    estado.verificador = construir_verificador()
    yield


limitador = Limiter(key_func=get_remote_address)
app = FastAPI(title="Detector de noticias falsas UADY", version="1.0", lifespan=ciclo_de_vida)
app.state.limiter = limitador
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.middleware("http")
async def encabezados_seguros(request: Request, call_next):
    respuesta = await call_next(request)
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["X-Frame-Options"] = "DENY"
    respuesta.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path in ("/", "/index.html"):
        # La pagina solo carga su propio script; nada de recursos externos.
        respuesta.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "connect-src 'self'; frame-ancestors 'none'")
    return respuesta


# ---------- modelos de entrada ----------

class Registro(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class TextoEntrada(BaseModel):
    texto: str = Field(min_length=1, max_length=20000)


class Comunicado(BaseModel):
    titulo: str = Field(min_length=1, max_length=500)
    texto: str = Field(min_length=1, max_length=100000)
    url: str = Field(default="", max_length=1000)
    fecha: str = Field(default="", max_length=40)
    fuente: str = Field(default="UADY", max_length=200)
    oficial: bool = True


class Etiqueta(BaseModel):
    veredicto: str = Field(pattern="^(verdadera|falsa)$")
    nota: str = Field(default="", max_length=2000)


def huella(contenido: str) -> str:
    return hashlib.sha256(contenido.encode("utf-8")).hexdigest()


# ---------- rutas ----------

@app.get("/", include_in_schema=False)
def pagina():
    return FileResponse(CARPETA_WEB / "index.html")


@app.get("/app.js", include_in_schema=False)
def script():
    return FileResponse(CARPETA_WEB / "app.js", media_type="application/javascript")


@app.get("/salud")
def salud():
    return {"estado": "ok", "comunicados": len(estado.verificador),
            "modelo_cargado": estado.modelo is not None,
            "almacen": getattr(estado.almacen, "nombre", None)}


@app.post("/auth/registro", status_code=status.HTTP_201_CREATED)
@limitador.limit(config.LIMITE_LOGIN)
def registro(request: Request, datos: Registro):
    try:
        with db.motor.begin() as con:
            resultado = con.execute(db.usuarios.insert().values(
                email=datos.email.lower(), hash_password=seguridad.hash_password(datos.password),
                rol="usuario"))
    except IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ese correo ya esta registrado")
    return {"id": resultado.inserted_primary_key[0], "email": datos.email.lower(), "rol": "usuario"}


@app.post("/auth/login")
@limitador.limit(config.LIMITE_LOGIN)
def login(request: Request, formulario: OAuth2PasswordRequestForm = Depends()):
    with db.motor.connect() as con:
        fila = con.execute(select(db.usuarios).where(
            db.usuarios.c.email == formulario.username.lower())).first()
    # Mismo mensaje si el correo no existe o la contrasena esta mal: asi no
    # se puede averiguar que correos estan registrados.
    if fila is None or not seguridad.verificar_password(fila.hash_password, formulario.password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Correo o contrasena incorrectos")
    return {"access_token": seguridad.crear_token(fila.id, fila.rol), "token_type": "bearer",
            "rol": fila.rol}


@app.get("/auth/yo")
def yo(usuario: dict = Depends(seguridad.usuario_actual)):
    return usuario


@app.post("/noticias/analizar")
@limitador.limit(config.LIMITE_ANALIZAR)
def analizar(request: Request, entrada: TextoEntrada,
             usuario: dict = Depends(seguridad.usuario_actual)):
    resultado = estado.verificador.analizar(entrada.texto)
    # Guardo solo el hash del texto: la bitacora sirve para estadisticas
    # sin acumular lo que escriben los usuarios.
    with db.motor.begin() as con:
        con.execute(db.consultas.insert().values(
            usuario_id=usuario["id"], huella_texto=huella(entrada.texto),
            respaldo=resultado["respaldo_oficial"],
            probabilidad_falsa=resultado["probabilidad_falsa"]))
    return resultado


@app.post("/noticias/similares")
@limitador.limit(config.LIMITE_ANALIZAR)
def similares(request: Request, entrada: TextoEntrada, k: int = Query(3, ge=1, le=10),
              usuario: dict = Depends(seguridad.usuario_actual)):
    return estado.verificador.similares(entrada.texto, k=k)


@app.get("/noticias")
def listar(limite: int = Query(50, ge=1, le=200), desde: int = Query(0, ge=0),
           usuario: dict = Depends(seguridad.usuario_actual)):
    consulta = (select(db.noticias.c.id, db.noticias.c.titulo, db.noticias.c.url,
                       db.noticias.c.fecha, db.fuentes.c.nombre.label("fuente"))
                .join(db.fuentes, db.noticias.c.fuente_id == db.fuentes.c.id)
                .order_by(db.noticias.c.id).offset(desde).limit(limite))
    with db.motor.connect() as con:
        return [dict(f._mapping) for f in con.execute(consulta)]


@app.post("/noticias/{noticia_id}/etiqueta", status_code=status.HTTP_201_CREATED)
def etiquetar(noticia_id: int, datos: Etiqueta,
              usuario: dict = Depends(seguridad.requiere_verificador)):
    with db.motor.begin() as con:
        if con.execute(select(db.noticias.c.id).where(db.noticias.c.id == noticia_id)).first() is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "No existe esa noticia")
        con.execute(db.etiquetas.insert().values(
            noticia_id=noticia_id, verificador_id=usuario["id"],
            veredicto=datos.veredicto, nota=datos.nota))
    return {"noticia_id": noticia_id, "veredicto": datos.veredicto}


def _id_fuente(con, nombre: str, oficial: bool) -> int:
    fila = con.execute(select(db.fuentes.c.id).where(db.fuentes.c.nombre == nombre)).first()
    if fila:
        return fila.id
    return con.execute(db.fuentes.insert().values(
        nombre=nombre, oficial=1 if oficial else 0)).inserted_primary_key[0]


@app.post("/admin/comunicados", status_code=status.HTTP_201_CREATED)
def cargar_comunicados(lista: list[Comunicado],
                       usuario: dict = Depends(seguridad.requiere_verificador)):
    if len(lista) > 2000:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Maximo 2000 por peticion")
    nuevos, repetidos = 0, 0
    for c in lista:
        try:
            with db.motor.begin() as con:
                fuente_id = _id_fuente(con, c.fuente, c.oficial)
                noticia_id = con.execute(db.noticias.insert().values(
                    fuente_id=fuente_id, titulo=c.titulo, url=c.url, fecha=c.fecha,
                    huella=huella(c.titulo + "\n" + c.texto))).inserted_primary_key[0]
            estado.almacen.guardar(noticia_id, {"titulo": c.titulo, "texto": c.texto,
                                                "url": c.url, "fecha": c.fecha})
            nuevos += 1
        except IntegrityError:
            repetidos += 1
    estado.verificador = construir_verificador()
    return {"nuevos": nuevos, "repetidos": repetidos, "comunicados": len(estado.verificador)}


@app.post("/admin/reindexar")
def reindexar(modo: str = Query("paralelo", pattern="^(secuencial|paralelo|distribuido)$"),
              procesos: int = Query(2, ge=1, le=8),
              usuario: dict = Depends(seguridad.requiere_verificador)):
    docs = [(str(c["id"]), f"{c['titulo']}\n{c['texto']}") for c in comunicados_oficiales()]
    inicio = time.perf_counter()
    detalle = None
    if modo == "secuencial":
        firmas = paralelo.firmas_secuencial(docs)
    elif modo == "paralelo":
        firmas = paralelo.firmas_paralelo(docs, procesos)
    else:
        resultado = distribuido.firmas_distribuido(docs, config.WORKER_URLS, config.WORKER_TOKEN)
        firmas, detalle = resultado["firmas"], resultado["workers"]
    segundos = time.perf_counter() - inicio
    estado.verificador = construir_verificador(firmas)
    return {"modo": modo, "documentos": len(docs), "segundos": round(segundos, 4),
            "workers": detalle}


@app.get("/estadisticas")
def estadisticas(usuario: dict = Depends(seguridad.usuario_actual)):
    with db.motor.connect() as con:
        por_respaldo = con.execute(select(db.consultas.c.respaldo, func.count())
                                   .group_by(db.consultas.c.respaldo)).all()
        total_noticias = con.execute(select(func.count()).select_from(db.noticias)).scalar()
        total_usuarios = con.execute(select(func.count()).select_from(db.usuarios)).scalar()
    return {"comunicados_indexados": len(estado.verificador), "noticias": total_noticias,
            "usuarios": total_usuarios,
            "consultas_por_respaldo": {r: n for r, n in por_respaldo}}
