"""Calculo distribuido de firmas MinHash entre varios servicios worker.

Es un esquema map-reduce sencillo:
1. map: el coordinador (la API) parte los documentos en un bloque por worker
   y se los manda por HTTP al mismo tiempo.
2. Cada worker calcula las firmas de su bloque (worker/main.py).
3. reduce: el coordinador junta los diccionarios de firmas.

Tolerancia a fallas: si un worker no responde (por ejemplo, el plan gratuito
de Render lo durmio y tarda en despertar), calculo su bloque localmente para
que la operacion no falle completa. El resultado dice que bloques se
recalcularon.

Seguridad: cada peticion lleva el encabezado X-Worker-Token con un secreto
compartido; los workers rechazan cualquier peticion sin el.
"""

import asyncio
import time

import httpx

from core.paralelo import firmas_secuencial, partir

TIEMPO_ESPERA = 120.0  # segundos; un servicio gratuito dormido tarda ~1 min en despertar


async def _enviar(cliente: httpx.AsyncClient, url: str, token: str, bloque):
    respuesta = await cliente.post(
        f"{url.rstrip('/')}/firmas",
        json={"docs": [{"id": d, "texto": t} for d, t in bloque]},
        headers={"X-Worker-Token": token},
    )
    respuesta.raise_for_status()
    return respuesta.json()["firmas"]


async def firmas_distribuido_async(docs, urls: list[str], token: str) -> dict:
    inicio = time.perf_counter()
    if not docs:
        return {"firmas": {}, "workers": [], "segundos": 0.0}
    urls = [u for u in urls if u]
    if not urls:
        return {
            "firmas": firmas_secuencial(docs),
            "workers": [{"url": "local", "estado": "sin workers configurados"}],
            "segundos": time.perf_counter() - inicio,
        }
    bloques = partir(docs, len(urls))
    firmas: dict[str, list[int]] = {}
    reporte = []
    async with httpx.AsyncClient(timeout=TIEMPO_ESPERA) as cliente:
        tareas = [_enviar(cliente, url, token, bloque) for url, bloque in zip(urls, bloques)]
        resultados = await asyncio.gather(*tareas, return_exceptions=True)
    for url, bloque, resultado in zip(urls, bloques, resultados):
        if isinstance(resultado, Exception):
            firmas.update(firmas_secuencial(bloque))
            reporte.append({"url": url, "documentos": len(bloque),
                            "estado": f"fallo ({type(resultado).__name__}); calculado local"})
        else:
            firmas.update(resultado)
            reporte.append({"url": url, "documentos": len(bloque), "estado": "ok"})
    return {"firmas": firmas, "workers": reporte, "segundos": time.perf_counter() - inicio}


def firmas_distribuido(docs, urls: list[str], token: str) -> dict:
    return asyncio.run(firmas_distribuido_async(docs, urls, token))
