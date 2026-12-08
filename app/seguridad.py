"""Autenticacion (quien eres) y autorizacion (que puedes hacer).

- Contrasenas: hash Argon2 (argon2-cffi). Nunca se guarda la contrasena.
- Sesion: token JWT firmado con HS256 que vence en JWT_MINUTOS.
- Roles: "usuario" puede analizar; "verificador" ademas carga comunicados,
  etiqueta noticias y reconstruye el indice.
"""

from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select

from app import config, db

_hasher = PasswordHasher()
esquema_oauth = OAuth2PasswordBearer(tokenUrl="/auth/login")

ROLES = ("usuario", "verificador")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verificar_password(hash_guardado: str, password: str) -> bool:
    try:
        return _hasher.verify(hash_guardado, password)
    except (VerifyMismatchError, VerificationError):
        return False


def crear_token(usuario_id: int, rol: str) -> str:
    ahora = datetime.now(timezone.utc)
    datos = {"sub": str(usuario_id), "rol": rol, "iat": ahora,
             "exp": ahora + timedelta(minutes=config.JWT_MINUTOS)}
    return jwt.encode(datos, config.JWT_SECRET, algorithm="HS256")


def usuario_actual(token: str = Depends(esquema_oauth)) -> dict:
    error = HTTPException(status.HTTP_401_UNAUTHORIZED, "Token invalido o vencido",
                          headers={"WWW-Authenticate": "Bearer"})
    try:
        # Fijo el algoritmo: asi nadie puede mandar un token con alg "none".
        datos = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
        usuario_id = int(datos["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise error
    # Leo el rol de la base y no del token: si a alguien le quitan el rol de
    # verificador, el cambio aplica de inmediato.
    with db.motor.connect() as con:
        fila = con.execute(select(db.usuarios).where(db.usuarios.c.id == usuario_id)).first()
    if fila is None:
        raise error
    return {"id": fila.id, "email": fila.email, "rol": fila.rol}


def requiere_verificador(usuario: dict = Depends(usuario_actual)) -> dict:
    if usuario["rol"] != "verificador":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Se requiere rol verificador")
    return usuario
