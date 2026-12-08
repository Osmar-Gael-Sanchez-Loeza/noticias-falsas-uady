"""Configuracion leida de variables de entorno (nunca de archivos en git)."""

import os
import secrets


def _url_base_datos() -> str:
    url = os.getenv("DATABASE_URL", "sqlite:///./local.db")
    # Render y otros dan "postgres://..."; SQLAlchemy con psycopg 3 necesita
    # "postgresql+psycopg://...".
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


DATABASE_URL = _url_base_datos()
MONGODB_URI = os.getenv("MONGODB_URI", "")

# Si no hay secreto configurado genero uno al azar: los tokens dejan de servir
# al reiniciar, pero nunca queda un secreto fijo escrito en el codigo.
JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)
JWT_MINUTOS = int(os.getenv("JWT_MINUTOS", "60"))

WORKER_TOKEN = os.getenv("WORKER_TOKEN", "")
WORKER_URLS = [u.strip() for u in os.getenv("WORKER_URLS", "").split(",") if u.strip()]
for _llave in ("WORKER_1_URL", "WORKER_2_URL"):
    if os.getenv(_llave):
        WORKER_URLS.append(os.getenv(_llave).strip())

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

LIMITE_ANALIZAR = os.getenv("LIMITE_ANALIZAR", "20/minute")
LIMITE_LOGIN = os.getenv("LIMITE_LOGIN", "10/minute")
