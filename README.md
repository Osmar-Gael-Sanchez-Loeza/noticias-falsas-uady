# Detector de noticias falsas sobre la UADY

Proyecto final de Programación Avanzada (MCC, FMAT-UADY).

Es un sitio web donde un usuario pega una noticia sobre la UADY y recibe dos respuestas:

1. **Si un comunicado oficial de la UADY la respalda**, la contradice (mismo tema pero con fechas o montos cambiados) o no la menciona.
2. **La probabilidad de que sea falsa**, combinando lo anterior con un modelo que aprendió cómo se redactan las noticias falsas en español.

No es un servicio oficial de la UADY.

---

## Índice

1. [Qué necesitas instalar](#1-qué-necesitas-instalar)
2. [Probarlo en tu computadora](#2-probarlo-en-tu-computadora)
3. [Cargar comunicados de la UADY](#3-cargar-comunicados-de-la-uady)
4. [Probar los workers en tu computadora (opcional)](#4-probar-los-workers-en-tu-computadora-opcional)
5. [Publicarlo en Render](#5-publicarlo-en-render)
6. [Sacar los resultados para el reporte](#6-sacar-los-resultados-para-el-reporte)
7. [Problemas comunes](#7-problemas-comunes)
8. [Cómo está organizado el proyecto](#8-cómo-está-organizado-el-proyecto)

---

## 1. Qué necesitas instalar

| Programa | Para qué | Cómo comprobar que ya lo tienes |
| --- | --- | --- |
| **Python 3.12 o 3.13** (no 3.14: algunas librerías todavía no tienen versión para 3.14) | Correr el proyecto | `python --version` |
| **Git** | Subir el código a GitHub | `git --version` |
| Cuenta de **GitHub** | Guardar el código; Render lo toma de ahí | — |
| Cuenta de **Render** (gratis, se puede entrar con GitHub) | Publicar el sitio en internet | — |

En Windows, al instalar Python marca la casilla **"Add Python to PATH"**.

---

## 2. Probarlo en tu computadora

Tarda unos 10 minutos. Todos los comandos se escriben en una terminal abierta **dentro de la carpeta del proyecto** (la que tiene este README).

### 2.1 Crear un entorno virtual

Un entorno virtual es una carpeta `.venv` donde se instalan las librerías del proyecto sin mezclarse con las demás de tu computadora.

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS o Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

Sabrás que funcionó porque la línea de la terminal empieza con `(.venv)`. Cada vez que abras una terminal nueva hay que volver a activarlo (solo la segunda línea).

### 2.2 Instalar las librerías

```bash
pip install -r requirements-dev.txt
```

Tarda unos minutos la primera vez.

### 2.3 Entrenar el modelo de redacción

```bash
python -m datos.entrenar_clasificador
```

Debe terminar en unos segundos y mostrar algo como `"exactitud": 0.7133`. Crea el archivo `modelos/clasificador.joblib`.

### 2.4 Correr las pruebas

```bash
python -m pytest -q
```

Resultado esperado: **`24 passed`**.

### 2.5 Arrancar el servidor

Primero se define la cuenta de **verificador** (la cuenta administradora, que puede cargar comunicados). Cambia el correo y la contraseña por los que quieras.

**Windows (PowerShell):**
```powershell
$env:ADMIN_EMAIL = "verificador@ejemplo.com"
$env:ADMIN_PASSWORD = "una-clave-larga-123"
$env:JWT_SECRET = "cualquier-texto-largo-y-al-azar"
uvicorn app.main:app --reload
```

**macOS o Linux:**
```bash
export ADMIN_EMAIL="verificador@ejemplo.com"
export ADMIN_PASSWORD="una-clave-larga-123"
export JWT_SECRET="cualquier-texto-largo-y-al-azar"
uvicorn app.main:app --reload
```

Deja esa terminal abierta mientras pruebas. Para detener el servidor: `Ctrl + C`.

### 2.6 Usarlo

- **Sitio web:** abre <http://localhost:8000>. Crea una cuenta (contraseña de 8 caracteres o más), pega una noticia y presiona **Analizar**.
- **Documentación de la API:** <http://localhost:8000/docs>. Ahí se puede probar cada ruta. Para las que piden sesión, presiona **Authorize** y escribe el correo y la contraseña.
- **Estado del servidor:** <http://localhost:8000/salud>.

Mientras no se carguen comunicados, todas las noticias saldrán como "Ningún comunicado oficial la respalda". Es lo esperado: falta el paso 3.

En local los datos se guardan en el archivo `local.db` (SQLite). Si quieres empezar de cero, detén el servidor y borra ese archivo.

---

## 3. Cargar comunicados de la UADY

Los comunicados se descargan primero a tu computadora y luego se suben a la API (la local o la de Render).

### 3.1 Descargarlos automáticamente

```bash
python -m datos.scraper_uady --max 150
```

- Visita hasta 150 páginas de uady.mx y guarda en `datos/uady/comunicados.jsonl` las que parecen noticias o comunicados.
- Respeta `robots.txt` (el archivo donde un sitio indica qué páginas no se deben descargar) y espera 2 segundos entre páginas, así que tarda varios minutos.
- Revisa el archivo resultante. Si salen pocos o salen páginas que no son comunicados, cambia en `datos/scraper_uady.py` la lista `PAGINAS_INICIALES` (por dónde empieza) y `PATRON_ENLACE` (qué enlaces sigue).

### 3.2 Agregarlos a mano (si el scraper no los encuentra)

Crea un archivo `.txt` por comunicado en `datos/uady/manual/`, con este formato:

```
Título del comunicado
https://www.uady.mx/enlace-del-comunicado
2026-11-20
Aquí va el texto completo del comunicado.
Puede ocupar varias líneas.
```

Línea 1: título. Línea 2: URL (puede quedar vacía). Línea 3: fecha (puede quedar vacía). Desde la línea 4: el texto.

### 3.3 Subirlos a la API

Con el servidor corriendo (paso 2.5), en **otra terminal** con el entorno virtual activado:

```bash
python -m datos.subir_comunicados --api http://localhost:8000 --email verificador@ejemplo.com
```

Pide la contraseña del verificador. Debe responder algo como `{'nuevos': 45, 'repetidos': 0, 'comunicados': 45}`. Si se sube dos veces el mismo comunicado, se cuenta como repetido y no se duplica.

Ahora prueba en el sitio con un párrafo copiado de un comunicado (debe salir "respaldada") y con el mismo párrafo cambiándole una fecha (debe salir "contradice").

El contenido de la UADY se usa solo con fines académicos y no se republica.

---

## 4. Probar los workers en tu computadora (opcional)

Los **workers** son servicios aparte que calculan las firmas MinHash; la API les reparte el trabajo (procesamiento distribuido). Para probarlos en local necesitas tres terminales, todas con el entorno virtual activado y la misma clave `WORKER_TOKEN`.

**Terminal 1 y terminal 2 (una con el puerto 8101 y otra con el 8102):**
```powershell
$env:WORKER_TOKEN = "clave-compartida-123"      # macOS/Linux: export WORKER_TOKEN="clave-compartida-123"
uvicorn worker.main:app --port 8101               # en la otra terminal: --port 8102
```

**Terminal 3 (la API):** las mismas variables del paso 2.5, más:
```powershell
$env:WORKER_TOKEN = "clave-compartida-123"
$env:WORKER_URLS = "http://localhost:8101,http://localhost:8102"
uvicorn app.main:app
```

En <http://localhost:8000/docs>, con la sesión del verificador, ejecuta `POST /admin/reindexar` con `modo = distribuido`. La respuesta debe mostrar los dos workers con `"estado": "ok"`.

---

## 5. Publicarlo en Render

Render es un servicio que publica aplicaciones en internet. El archivo `render.yaml` ya describe todo lo que hay que crear, así que no hay que configurar servidores a mano.

### 5.1 Subir el código a GitHub

1. En GitHub, crea un repositorio nuevo **vacío** (puede ser privado), sin README.
2. En la carpeta del proyecto:

```bash
git init
git add .
git commit -m "Detector de noticias falsas UADY"
git branch -M main
git remote add origin https://github.com/USUARIO/NOMBRE-DEL-REPO.git
git push -u origin main
```

El archivo `.gitignore` evita que se suban `.venv`, `local.db`, `.env`, el modelo entrenado (Render lo entrena solo) y los comunicados descargados de la UADY (esos se suben por la API, paso 5.3, para no republicarlos en GitHub).

### 5.2 Crear los servicios en Render

1. Entra a <https://dashboard.render.com> y conecta tu cuenta de GitHub.
2. Presiona **New → Blueprint** y elige el repositorio.
3. Render muestra lo que va a crear:
   - `noticias-db`: base de datos PostgreSQL
   - `noticias-api`: la API y el sitio web
   - `noticias-worker-1` y `noticias-worker-2`: los workers
4. Te pedirá tres valores:
   - `ADMIN_EMAIL` y `ADMIN_PASSWORD`: la cuenta verificador del sitio publicado.
   - `MONGODB_URI`: **déjalo vacío.** Así el texto de las noticias se guarda como JSON en PostgreSQL. Solo se llena si crean una base gratuita en MongoDB Atlas.
5. Presiona **Apply**. El primer despliegue tarda varios minutos.

`JWT_SECRET` (firma de las sesiones) y `WORKER_TOKEN` (clave entre la API y los workers) los genera Render solo.

### 5.3 Comprobar que funciona

1. En el panel de Render, abre `noticias-api` y copia su URL (algo como `https://noticias-api-xxxx.onrender.com`).
2. Abre `URL/salud`. Debe decir `"estado": "ok"` y `"modelo_cargado": true`.
3. En `noticias-api` → **Environment**, revisa que `WORKER_1_URL` y `WORKER_2_URL` tengan las URLs de los workers. Si están vacías, cópialas a mano desde la página de cada worker y guarda.
4. Sube los comunicados al sitio publicado:

```bash
python -m datos.subir_comunicados --api https://noticias-api-xxxx.onrender.com --email EL_ADMIN_EMAIL_QUE_PUSISTE
```

5. En `URL/docs`, con la sesión del verificador, ejecuta `POST /admin/reindexar` con `modo = distribuido`.

### 5.4 Límites del plan gratuito

- Cada servicio **se duerme tras 15 minutos sin visitas** y tarda cerca de un minuto en despertar. Antes de presentar, abre el sitio y `/salud` de cada worker.
- La base de datos gratuita **expira 30 días después de crearse**.
- Detalles: <https://render.com/docs/free>.

---

## 6. Sacar los resultados para el reporte

Con el entorno virtual activado:

| Comando | Qué mide | Dónde guarda |
| --- | --- | --- |
| `python -m datos.entrenar_clasificador` | Exactitud y F1 del modelo de redacción con FakeDeS | `reporte/metricas_fakedes.json` |
| `python -m datos.evaluar_uady` | Exactitud y F1 con noticias de la UADY (verdaderas y alteradas) | `reporte/metricas_uady.json` |
| `python -m datos.medir_paralelismo` | Tiempo secuencial contra 2 y 4 procesos | `reporte/tiempos.json` y `reporte/figuras/tiempos.png` |

Para medir también con los workers de Render (el valor de `WORKER_TOKEN` está en Render → `noticias-api` → **Environment**):

```bash
python -m datos.medir_paralelismo --workers https://noticias-worker-1-xxxx.onrender.com https://noticias-worker-2-xxxx.onrender.com --token VALOR_DE_WORKER_TOKEN
```

Rumores reales que la UADY haya desmentido se pueden agregar en `datos/uady/rumores.jsonl`, una línea por rumor:
```
{"texto": "texto del rumor", "etiqueta": "falsa"}
```

**Reporte:** sube la carpeta `reporte/` completa a Overleaf y compila con pdfLaTeX. Lo que aparece en **rojo** son datos pendientes (nombres, URLs y resultados con la UADY).

---

## 7. Problemas comunes

| Problema | Solución |
| --- | --- |
| Windows: `Activate.ps1 no se puede cargar porque la ejecución de scripts está deshabilitada` | Ejecuta `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` y vuelve a activar el entorno. Solo aplica a esa terminal. |
| `python` no se reconoce | Reinstala Python marcando "Add Python to PATH", o usa `py` en lugar de `python`. |
| Error al instalar `numpy` o `pandas` | Revisa `python --version`: debe ser 3.12 o 3.13. |
| `ModuleNotFoundError: No module named 'app'` (o `core`, `datos`) | Ejecuta los comandos desde la carpeta del proyecto, la que tiene este README. |
| `uvicorn` no se reconoce | El entorno virtual no está activado (paso 2.1). |
| `/salud` dice `"modelo_cargado": false` | Falta el paso 2.3 (en local) o falló el build en Render (revisa sus **Logs**). |
| `401 Token invalido o vencido` | La sesión dura 60 minutos; vuelve a iniciar sesión. |
| `403 Se requiere rol verificador` | Esa acción solo la puede hacer la cuenta `ADMIN_EMAIL`. |
| `429 Too Many Requests` | Límite de peticiones por minuto; espera un minuto. |
| El sitio de Render tarda en abrir | Estaba dormido; espera cerca de un minuto. |
| En `reindexar` un worker sale con `fallo` | El worker estaba dormido o `WORKER_TOKEN` no coincide. Su parte se calculó en la API, así que el resultado es correcto; abre `/salud` del worker y repite. |

---

## 8. Cómo está organizado el proyecto

```
app/       API (FastAPI), base de datos, seguridad y almacén de textos
core/      algoritmos: texto, índice invertido, MinHash/LSH, paralelo, distribuido, clasificador, verificador
worker/    servicio que calcula firmas MinHash (se publica dos veces)
web/       página HTML y su JavaScript
datos/     corpus FakeDeS, scraper de la UADY y scripts de carga, evaluación y medición
tests/     pruebas automáticas (pytest)
reporte/   reporte en LaTeX para Overleaf, métricas y figuras
```

### Dónde se cumple cada requisito del proyecto

| Requisito | Archivos |
| --- | --- |
| Estructuras de datos eficientes | `core/indice_invertido.py`, `core/minhash.py` (MinHash y LSH programados por nosotros) |
| Paralelismo | `core/paralelo.py` (varios procesos con `multiprocessing`) |
| Procesamiento distribuido | `core/distribuido.py` (la API reparte el trabajo) y `worker/main.py` (los workers) |
| Nube | `render.yaml` (PostgreSQL, API y 2 workers en el plan gratuito de Render) |
| API REST | `app/main.py` (documentación automática en `/docs`) |
| Autenticación y autorización | `app/seguridad.py`: contraseñas con Argon2, sesiones con JWT, roles `usuario` y `verificador`; límite de peticiones por IP |
| Datos estructurados | `app/db.py`: tablas de usuarios, fuentes, noticias, etiquetas y consultas |
| Datos no estructurados | `app/almacen.py`: texto completo como JSON (MongoDB si se configura; si no, PostgreSQL) |
| Análisis de datos | `core/verificador.py`, `core/clasificador.py`, `datos/evaluar_uady.py` |
| Pruebas | `tests/`: 24 pruebas, incluidos casos frontera |
| Web | `web/index.html`, `web/app.js` |

### Rutas de la API

| Método | Ruta | Quién la puede usar |
| --- | --- | --- |
| POST | `/auth/registro` | cualquiera |
| POST | `/auth/login` | cualquiera (devuelve el token de sesión) |
| GET | `/auth/yo` | usuario con sesión |
| POST | `/noticias/analizar` | usuario con sesión |
| POST | `/noticias/similares` | usuario con sesión |
| GET | `/noticias` | usuario con sesión |
| GET | `/estadisticas` | usuario con sesión |
| POST | `/noticias/{id}/etiqueta` | verificador |
| POST | `/admin/comunicados` | verificador |
| POST | `/admin/reindexar?modo=secuencial\|paralelo\|distribuido` | verificador |
| GET | `/salud` | cualquiera |

### Docker (alternativa al paso 2)

Si tienen Docker instalado, se puede levantar todo junto (PostgreSQL, MongoDB, la API y los dos workers):

```bash
cp variables.ejemplo .env      # en Windows: copy variables.ejemplo .env
# editar .env y cambiar todos los valores
docker compose up --build
```

Después, abrir <http://localhost:8000>.

---

## Datos y licencias

- **FakeDeS** (Spanish Fake News Corpus, versiones 1.0 y 2.0): <https://github.com/jpposadas/FakeNewsCorpusSpanish>, licencia CC BY 4.0 (`datos/fakedes/LICENSE.txt`). Citar: Gómez-Adorno et al. (2021), *Overview of FakeDeS at IberLEF 2021*, Procesamiento del Lenguaje Natural 67, 223–231; y Posadas-Durán et al. (2019), Journal of Intelligent & Fuzzy Systems 36(5), 4869–4876.
- **Comunicados de la UADY:** propiedad de la UADY; se usan solo con fines académicos y no se republican.
