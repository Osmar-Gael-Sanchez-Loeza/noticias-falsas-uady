"""Almacen no estructurado: el texto completo de cada noticia como documento JSON.

Con MONGODB_URI (por ejemplo, un cluster gratuito de MongoDB Atlas) se usa
MongoDB. Sin el, se guarda el mismo documento JSON en la tabla textos_json de
la base relacional, para que el proyecto funcione igual en local y en pruebas.
"""

import json

from sqlalchemy import select

from app import config, db


class AlmacenSQL:
    nombre = "sql (textos_json)"

    def __init__(self, motor):
        self.motor = motor

    def guardar(self, noticia_id: int, documento: dict) -> None:
        datos = json.dumps(documento, ensure_ascii=False)
        with self.motor.begin() as con:
            con.execute(db.textos_json.delete().where(db.textos_json.c.noticia_id == noticia_id))
            con.execute(db.textos_json.insert().values(noticia_id=noticia_id, documento=datos))

    def todos(self) -> dict[int, dict]:
        with self.motor.connect() as con:
            filas = con.execute(select(db.textos_json)).all()
        return {f.noticia_id: json.loads(f.documento) for f in filas}


class AlmacenMongo:
    nombre = "mongodb"

    def __init__(self, uri: str):
        from pymongo import MongoClient  # solo se importa si se usa
        self.coleccion = MongoClient(uri, serverSelectionTimeoutMS=8000)["noticias_uady"]["textos"]

    def guardar(self, noticia_id: int, documento: dict) -> None:
        self.coleccion.replace_one({"_id": noticia_id}, {"_id": noticia_id, **documento}, upsert=True)

    def todos(self) -> dict[int, dict]:
        return {d.pop("_id"): d for d in self.coleccion.find({})}


def crear_almacen(motor=None):
    if config.MONGODB_URI:
        return AlmacenMongo(config.MONGODB_URI)
    return AlmacenSQL(motor or db.motor)
