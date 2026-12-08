"""Base de datos estructurada (PostgreSQL en Render, SQLite en pruebas).

Tablas
- usuarios: cuentas y rol (usuario o verificador).
- fuentes: de donde viene cada noticia (UADY, FakeDeS, usuario...).
- noticias: metadatos de cada noticia o comunicado.
- etiquetas: veredicto humano de un verificador sobre una noticia.
- consultas: bitacora de analisis (sin guardar el texto, solo su hash).

El texto completo de cada noticia va al almacen no estructurado (almacen.py).
"""

from datetime import datetime, timezone

from sqlalchemy import (Column, DateTime, Float, ForeignKey, Integer, MetaData,
                        String, Table, Text, UniqueConstraint, create_engine)

from app import config

metadata = MetaData()


def ahora():
    return datetime.now(timezone.utc)


usuarios = Table(
    "usuarios", metadata,
    Column("id", Integer, primary_key=True),
    Column("email", String(254), unique=True, nullable=False),
    Column("hash_password", String(200), nullable=False),
    Column("rol", String(20), nullable=False, default="usuario"),
    Column("creado", DateTime(timezone=True), default=ahora),
)

fuentes = Table(
    "fuentes", metadata,
    Column("id", Integer, primary_key=True),
    Column("nombre", String(200), unique=True, nullable=False),
    Column("oficial", Integer, nullable=False, default=0),  # 1 = fuente oficial UADY
)

noticias = Table(
    "noticias", metadata,
    Column("id", Integer, primary_key=True),
    Column("fuente_id", Integer, ForeignKey("fuentes.id"), nullable=False),
    Column("titulo", String(500), nullable=False),
    Column("url", String(1000), default=""),
    Column("fecha", String(40), default=""),
    Column("huella", String(64), nullable=False),  # sha256 del texto: evita duplicados
    Column("creado", DateTime(timezone=True), default=ahora),
    UniqueConstraint("huella", name="uq_noticias_huella"),
)

etiquetas = Table(
    "etiquetas", metadata,
    Column("id", Integer, primary_key=True),
    Column("noticia_id", Integer, ForeignKey("noticias.id"), nullable=False),
    Column("verificador_id", Integer, ForeignKey("usuarios.id"), nullable=False),
    Column("veredicto", String(20), nullable=False),  # verdadera | falsa
    Column("nota", Text, default=""),
    Column("creado", DateTime(timezone=True), default=ahora),
)

consultas = Table(
    "consultas", metadata,
    Column("id", Integer, primary_key=True),
    Column("usuario_id", Integer, ForeignKey("usuarios.id"), nullable=False),
    Column("huella_texto", String(64), nullable=False),
    Column("respaldo", String(20), nullable=False),
    Column("probabilidad_falsa", Float, nullable=False),
    Column("creado", DateTime(timezone=True), default=ahora),
)

# Respaldo para el texto cuando no hay MongoDB configurado.
textos_json = Table(
    "textos_json", metadata,
    Column("noticia_id", Integer, ForeignKey("noticias.id"), primary_key=True),
    Column("documento", Text, nullable=False),
)


def crear_motor(url: str | None = None):
    url = url or config.DATABASE_URL
    argumentos = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=argumentos, pool_pre_ping=True)


motor = crear_motor()


def crear_tablas(m=None):
    metadata.create_all(m or motor)
