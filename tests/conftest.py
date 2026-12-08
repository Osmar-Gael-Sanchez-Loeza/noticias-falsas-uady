import os
import sys
import tempfile
from pathlib import Path

# Configuro todo ANTES de importar la app: la base de datos se elige al importar.
_carpeta = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_carpeta}/prueba.db"
os.environ["JWT_SECRET"] = "secreto-solo-para-pruebas"
os.environ["ADMIN_EMAIL"] = "verificador@ejemplo.com"
os.environ["ADMIN_PASSWORD"] = "clave-segura-123"
os.environ["WORKER_TOKEN"] = "token-de-prueba"
os.environ["LIMITE_ANALIZAR"] = "1000/minute"
os.environ["LIMITE_LOGIN"] = "1000/minute"
os.environ.pop("MONGODB_URI", None)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
