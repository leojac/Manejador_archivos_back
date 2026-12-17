# Estándares de backend

Guía para construir, probar y entregar cualquier backend del equipo en FastAPI (con MongoDB cuando el proyecto lo use). Es la primera guía de backend, a la par de las de React y Astro. Si una regla de aquí choca con el código, manda el código: se corrige la guía. Esta guía detalla el estándar común de backend (repositorio de estándares, `ESTANDAR_BACKEND.md`); si se contradicen, manda el común.

## Índice

1. [Propósito y alcance](#1-propósito-y-alcance)
2. [Principios](#2-principios)
3. [Flujo de trabajo](#3-flujo-de-trabajo)
4. [Verificación local: `npm run verify`](#4-verificación-local-npm-run-verify)
5. [Arquitectura](#5-arquitectura)
6. [FastAPI](#6-fastapi)
7. [MongoDB](#7-mongodb)
8. [Seguridad](#8-seguridad)
9. [Pruebas y cobertura](#9-pruebas-y-cobertura)
10. [Calidad estática: ruff y mypy](#10-calidad-estática-ruff-y-mypy)
11. [Contrato con el front](#11-contrato-con-el-front)
12. [Windows, codificación y procesos](#12-windows-codificación-y-procesos)
13. [Documentación](#13-documentación)
14. [Checklist antes de integrar](#14-checklist-antes-de-integrar)
15. [Docker y puertos](#15-docker-y-puertos)

---

## 1. Propósito y alcance

- **Aplica a:** APIs nuevas y cambios en las existentes. Una API pequeña (por ejemplo, un manejador de archivos) adopta lo que le aplique y omite el resto, como MongoDB.
- **Cómo leerlo:** cada regla es **obligatoria** salvo que diga "recomendado".
- **Fuera de alcance:** las reglas de negocio de cada producto y todo lo de frontend (aquí solo se cubre el contrato con el front).

## 2. Principios

- **Cambios pequeños y verificables.** Una rama por tema, un commit por intención y cada cambio llega con su prueba.
- **No inventar reglas de negocio.** Si falta una regla, se marca como pendiente y se pregunta.
- **Lo que no se prueba se rompe.** Un bug corregido deja una prueba que lo reproduce.
- **Configurable, no fijo en el código.** Rutas, límites, orígenes CORS y ambientes salen de variables de entorno.
- **Fallar con un mensaje útil.** El error dice qué pasó, dónde y qué hacer. Nunca incluye secretos ni detalles internos.
- **Todo recurso tiene tope.** Tamaño de subida, tiempo de espera, concurrencia, caché y página de listado.
- **Lo que se puede automatizar, se automatiza.** Una regla que solo vive en esta guía se olvida; si es comprobable, entra a `npm run verify`.
- **Un cambio visible se documenta.** Va a `docs/`, a `.env.example` y, si cambia el contrato, al front.

## 3. Flujo de trabajo

### Ramas y commits

- Nunca se trabaja directo en `main`. La rama lleva uno de estos prefijos: `feature/`, `fix/`, `hotfix/`, `release/`, `chore/`, `docs/`, `refactor/`, `ci/` o `test/`.
- Commits convencionales y en español: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`.
- Nunca se suben `.env`, `.venv/`, llaves (`*.pem`, `*.key`), bases locales, cachés ni reportes con datos del ambiente. El `.gitignore` los cubre desde el primer commit.

### Hooks y CI

Los hooks se instalan solos con `npm install` (script `prepare`, que apunta git a `.githooks/`).

| Momento | Qué corre |
| --- | --- |
| Commit-msg | Valida Conventional Commits con `scripts/check_commits.py`, igual que la CI |
| Pre-commit | Valida el prefijo de la rama y corre `npm run check` |
| Pre-push | Corre `npm run verify` |
| CI de GitHub | `.github/workflows/ci.yml` corre `npm run verify` en Linux al subir a `main` y en cada pull request dirigido a `main` |
| CI de Gitea | `.gitea/workflows/ci.yml` corre `npm run verify` en Linux |

La rama protegida no se integra con la CI en rojo.

## 4. Verificación local: `npm run verify`

La CI **no** debe ser donde se descubren los errores. Todo proyecto trae `scripts/verify.py` y estos comandos, y la CI ejecuta exactamente el mismo:

| Comando | Para qué | Incluye pytest |
| --- | --- | --- |
| `npm run check` | Verificación rápida antes de cada commit | No |
| `npm run verify` | Verificación completa antes de abrir un PR o subir | Sí, con cobertura |
| `npm run lint` · `typecheck` · `test` · `test:cov` | Una sola herramienta, para iterar | — |

`verify` corre **todos** los pasos aunque alguno falle, para ver todos los errores de una vez, y termina con un resumen y código de salida 1 si algo falló.

| Paso | Qué comprueba |
| --- | --- |
| Entorno | Versión de Python y herramientas instaladas (ruff, mypy, pytest, pytest-cov, httpx2) |
| Archivos obligatorios | `README.md`, `.env.example`, `.gitignore`, `pyproject.toml`, `requirements*.in` y `requirements*.txt` |
| Compilación | `compileall` sobre `app`, `tests` y `scripts` |
| ruff | Errores reales (sintaxis, imports sin usar, nombres indefinidos) |
| Formato | `ruff format --check` |
| Lista de mypy | Todo módulo de `app/` está en `[tool.mypy].files`; ninguna entrada apunta a un archivo borrado |
| mypy | Tipado de los módulos de la lista |
| `.env.example` | Cada variable `APP_*` que lee `core/config.py` está documentada, y al revés |
| Reglas de código | Sin `print`, sin `os.environ`/`os.getenv` fuera de `config.py`, sin `shell=True`, sin `except:` ni `except Exception: pass` mudos |
| Archivos versionados | Sin `.env`, llaves, `.venv` ni `__pycache__` en git |
| pytest + cobertura | Pruebas con cobertura de ramas y piso global de 80 % (solo en `verify`) |

Reglas:

- **Un paso nuevo se agrega cuando una regla se rompe dos veces.** El script vive en `scripts/verify.py`, es Python puro (sin dependencias) y funciona igual en Windows, Linux y CI.
- **`scripts/py.mjs` lanza Python con el `.venv` del proyecto** si existe, para que `npm run` no dependa de tener el entorno activado.
- **Antes de subir, `npm run verify` debe terminar en verde.** Subir "a ver qué dice la CI" no es un flujo válido.

## 5. Arquitectura

El backend se organiza por función del producto, no por tipo de archivo, y dentro de cada función las dependencias solo van hacia abajo.

```text
app/main.py          Crea la app, CORS y routers; registra el manejo de errores antes de CORS.
app/<función>/       Una carpeta por función del producto (`archivos/`, `clientes/`...):
  router.py            HTTP y WebSocket: reciben, validan con schemas y delegan. Sin lógica de negocio.
  schemas.py           Contratos Pydantic de entrada y salida.
  service.py           Casos de uso: reglas, orquestación y errores de negocio.
  repository.py        Acceso a datos (solo si el proyecto persiste): consultas, proyecciones, agregaciones.
app/core/            Infraestructura: config.py, errors.py, health.py, seguridad, workspace, colas, caché.
tests/               Espejo de app/: tests/archivos, tests/core...
scripts/             verify.py, py.mjs y utilidades de operación.
docs/                Guías del proyecto, enlazadas desde docs/README.md.
```

**Reglas de dependencia**

- `router → service → repository`. Un repositorio no importa un servicio y un servicio no conoce `Request` ni `WebSocket`.
- **Endpoint delgado:** valida, llama a un servicio y responde. Si la ruta tiene más de unas cuantas líneas de lógica, esa lógica va en un servicio.
- **Configuración desde `core/config.py`**, nunca con `os.getenv` ni `os.environ` disperso (lo comprueba `verify`). Una variable nueva va en `Settings` y en `.env.example`, con comentario y valor por defecto razonable.
- **La configuración falla al arrancar** si es insegura o inválida (por ejemplo, CORS `*` en producción), no en la primera petición.
- **El backend no crea bases, colecciones ni índices al arrancar.** Eso lo hace el proyecto de infraestructura.
- **Un archivo, una responsabilidad.** Un servicio que crece sin freno se divide por caso de uso, no por tipo de dato.

**Nombres**

- Carpetas y módulos en `snake_case` minúsculas (`archivos`, `core`).
- Rutas en inglés y `kebab-case` (`/compress-image`); mensajes de error en español.
- Si la entidad tiene un ID funcional visible (`ARC-0007`), se distingue del `_id` técnico de Mongo y se documenta el prefijo.

## 6. FastAPI

### Rutas

- **Autenticación en el router**, no en cada función: `APIRouter(prefix="/tests", tags=["Tests"], dependencies=[Depends(get_current_user)])`. Lo exclusivo de administración usa `Depends(require_admin)`. Un router público es una excepción que se justifica.
- **Orden de rutas:** las fijas van antes que las de parámetro. `/executions/login-options` se declara antes de `/executions/{execution_id}`.
- **Versión en el prefijo** de las APIs publicadas (`/api/v1`).
- **Mensajes en español** y accionables: `HTTPException(status_code=409, detail="Solo se pueden reintentar ciclos fallidos o parciales")`.
- **Trabajo largo** con `BackgroundTasks` o cola, nunca dentro del request. Si un endpoint deja algo en cola, **también lo dispara**.
- **Documentar los errores** de cada router con `responses={...}` y un modelo `ErrorResponse`, para que `/docs` y el OpenAPI los muestren.

| Código | Cuándo |
| --- | --- |
| 201 | Se creó un recurso |
| 202 | Se encoló trabajo |
| 404 | No existe |
| 409 | Conflicto de estado |
| 413 | Demasiado grande |
| 422 | Validación fallida (Pydantic lo da solo) o archivo no procesable |
| 503 / 504 | Recurso ocupado / tiempo agotado |

### Schemas (Pydantic v2)

- **Entrada:** un modelo de request con `Field` y límites (`max_length`, `ge`, `le`): `timeout: int = Field(60, ge=1, le=300)`. En formularios, `Form(min_length=1, max_length=120)`. Los tipos `Annotated` reutilizables (`OutputName`) viven en el `schemas.py` del módulo (`app/archivos/schemas.py`).
- **Salida:** `response_model` en toda ruta que devuelve JSON, incluido `/health`. Los campos nuevos son **opcionales** o con valor por defecto (`Field(default_factory=list)`), para no romper documentos viejos ni versiones anteriores del front.
- **Validadores** (`field_validator`, `model_validator`) para normalizar y rechazar duplicados; no se valida a mano en el servicio.
- **No exponer `_id` de Mongo**; se usan IDs funcionales.

### Async y concurrencia

- **No bloquear el event loop.** pymongo, Pillow, PDF y procesos son síncronos: en rutas `async` van al pool de hilos (`run_in_threadpool`).
- **Toda espera externa tiene tiempo límite:** `asyncio.timeout(...)` en operaciones largas (responde 504), `timeout` en HTTP y `maxTimeMS` en Mongo. El tiempo sale de configuración.
- **Recursos con tope:** un semáforo para el trabajo pesado (`APP_MAX_CONCURRENT_OPERATIONS`), colas con tamaño máximo y cachés con TTL y límite de bytes.
- **Al cancelar, se limpia:** los procesos hijos y los temporales se liberan en `finally`.

### Archivos subidos y devueltos

- **Subidas con tope:** se rechazan por `Content-Length` antes de recibir el cuerpo (`core/limits.py`), se leen por bloques y se corta con `413` al pasar el límite configurado.
- **Tipo permitido:** se valida por extensión contra una lista cerrada y, si el servicio abre el archivo, un archivo corrupto se traduce a `422`, no a `500`.
- **Nombre de salida:** nunca se usa tal cual; se reduce a `Path(nombre).name` y se rechaza vacío o con `..`.
- **ZIP:** se extrae solo tras validar cada ruta (`is_relative_to`, sin `..` ni rutas absolutas) y con límites de número de archivos y tamaño descomprimido. Un ZIP inválido es `422`.
- **Temporales por petición** en un directorio propio (`core/workspace.py`): se borran **siempre**, si la petición falla al salir de la dependencia y si tiene éxito en una tarea de fondo tras enviar el archivo. Una ruta que crea un temporal sin esta garantía no se integra.
- **Respuestas con archivo** declaran `response_class=FileResponse` y la CORS expone `Content-Disposition` para que el front lea el nombre.

### Listados

- **Todo listado se pagina:** `/page` (página y total) o `/cursor` (cursor opaco), con `limit` acotado: `Query(100, ge=1, le=500)`.
- **Las agregaciones proyectan solo lo necesario.** Un campo pesado (`spec`, `response`) se excluye salvo que se pida (`include_payload=False`).

### Errores y observabilidad

- `register_error_handling` (`core/errors.py`) registra la excepción una sola vez en el servidor (`logger.exception`), responde `500` con un mensaje genérico, sin detalles internos, y asigna a cada petición un `request_id` que va en la respuesta, en `X-Request-ID` y en el log. Se llama **antes** de agregar `CORSMiddleware`.
- Los errores esperados del servicio son una excepción propia (`FileOperationError`) que la ruta traduce a un código HTTP; el servicio no importa `HTTPException`.
- Existen `/health` (el proceso vive) y `/ready` (puede atender: base y almacenamiento), sin autenticación.
- Cada petición deja una línea JSON con `request_id`, método, ruta, estado y duración (`core/logs.py`); sin consulta, cuerpo ni datos personales.
- Los logs usan `logging` con nivel configurable; nunca `print` (lo comprueba `verify`).

## 7. MongoDB

Aplica solo a proyectos que persisten en Mongo; un servicio sin base de datos no incluye `repositories/`.

- **Repositorios con funciones pequeñas y nombre de intención:** `create_execution_pending`, `update_execution`, `resumenes_por_ejecucion`.
- **Proyecciones siempre.** Se pide solo lo que se usa: `{"errors.type": 1}`, no el documento completo.
- **Un solo viaje:** un `$in` con todos los IDs, no un `find_one` por renglón (patrón N+1).
- **Actualizaciones con `$set` de campos permitidos.** Nunca se reemplaza el documento ni se aceptan claves que empiecen con `$`. Los campos protegidos (`_id`, ID funcional, `created_at`) se bloquean.
- **IDs funcionales con un contador atómico** (`get_next_sequence("ARC", "ARC")` sobre la colección `Counters`). Nunca con `count()`.
- **Upsert idempotente** en scripts de registro: se busca por una clave estable y se conservan los campos capturados a mano. Antes de cambiar documentos existentes se guarda un respaldo.
- **Un fallo de lectura secundario no tumba la respuesta.** Si un resumen falla, se muestra el registro sin resumen y se registra con `logger.warning`.
- **Todo acceso lleva `maxTimeMS`** y los listados, paginación.
- **Las pruebas de integración usan una base aislada** (`<proyecto>_test_<hex>`), nunca la de desarrollo.

## 8. Seguridad

- **Secretos solo en variables de entorno.** Ni en el código, ni en argumentos de proceso (la contraseña va por variable y el argumento queda vacío), ni en logs, reportes o respuestas. El `.env` nunca se versiona; `.env.example` no lleva valores reales.
- **Redactar antes de guardar:** headers sensibles, tokens y correos (`l***@...`). Un tipo `Secreto(str)` cuyo `repr` es `'****'` evita fugas en trazas de error.
- **Datos sensibles en reposo:** si un dato sensible se guarda en Mongo, se cifra (Fernet).
- **Rutas de archivos:** se resuelven y se exige `ruta.is_relative_to(base)` antes de servir o ejecutar algo.
- **SSRF:** las peticiones a URLs que manda el usuario pasan por un validador que bloquea localhost, IPs internas y metadata, y usa una lista de hosts permitidos en producción.
- **JWT:** se valida `sub` y `type`, cada token lleva identificador único y los claims reservados los fija el servidor. El WebSocket también exige token. Los tokens internos entre servicios usan HMAC con `SECRET_KEY`.
- **Contraseñas:** hash con algoritmo adaptativo; un hash corrupto se rechaza de forma segura. Correos e identificadores de acceso se normalizan (minúsculas, sin espacios) para evitar duplicados.
- **CORS:** lista explícita de orígenes y de métodos desde configuración. Nunca `*` en producción; la configuración se niega a arrancar así.
- **Arranque en producción:** se rechazan secretos cortos, algoritmos JWT no permitidos y CORS global.
- **Dependencias:** los rangos se editan en `requirements.in` y `requirements-dev.in`; `uv pip compile` genera los `requirements*.txt` con versiones exactas y hashes, que no se editan a mano. `pip-audit` corre en `verify`.

## 9. Pruebas y cobertura

### Niveles

Cada regla se prueba en el nivel más bajo que la detecte. La base real y los servicios externos se reservan para lo que solo se ve integrado.

| Nivel | Qué cubre | Dónde |
| --- | --- | --- |
| Unidad | Funciones puras, configuración, normalizadores, conversiones. Sin red ni Mongo | `tests/<área>/test_*.py` |
| Servicio | Casos de uso; con repositorio simulado si hay base de datos | `tests/<función>/test_service.py` |
| Ruta | Contrato HTTP con `TestClient`, auth simulada por `get_current_user` | `tests/<función>/test_router.py` |
| Integración | Mongo real aislado, cola, worker | `tests/integration`, marca `mongo` |

### Cómo escribirlas

- **Un comportamiento por prueba, con nombre que lo diga:** `test_el_directorio_temporal_se_borra_cuando_la_peticion_falla`, no `test_cleanup_2`. Patrón Preparar, Actuar, Comprobar.
- **Deterministas:** sin fechas actuales sin controlar, sin `sleep` salvo para provocar un tiempo agotado, sin orden aleatorio, sin red en unidad; `tmp_path` para archivos y `monkeypatch` para el entorno.
- **Aisladas:** cada prueba deja el estado como estaba. La configuración está cacheada (`get_settings`): un `autouse` de `conftest.py` la reinicia antes y después de cada prueba, y las variables se cambian con `monkeypatch.setenv`.
- **Fixtures compartidas en `conftest.py`:** `client`, imágenes y ZIP de ejemplo, `mongo_db` si aplica.
- **`--import-mode=importlib`:** las carpetas de `tests/` no son paquetes. Los módulos auxiliares **no** se llaman `test_*.py`.
- **Simular en el borde, no en el centro:** se simula el repositorio, el conversor externo o el proceso hijo, no la función que se quiere probar.
- **Para cada bug, primero la prueba que falla** y después la corrección.
- **Cada ruta nueva prueba** el caso feliz, el `422`, el `413` si recibe archivos, y que el temporal se borre al fallar.

### Cobertura

| Alcance | Meta |
| --- | --- |
| Global (piso, con ramas) | 80 % mínimo; `verify` y la CI fallan por debajo |
| Código nuevo | 80 % o más |
| Reglas de negocio, conversiones y seguridad | 100 % |
| Siguiente escalón global | 70 %, empezando por lo que está por debajo de 50 % |

- El piso vive en `pyproject.toml` (`[tool.coverage.report] fail_under`, `branch = true`), así que no se repite en cada comando.
- **Se revisan las líneas faltantes, no solo el número:** `npm run test:cov` muestra `term-missing`.
- **No se escriben pruebas sin aserciones para subir el porcentaje.**
- **Prioridad:** ramas de error (404, 409, 413, tiempo agotado, cancelación), límites y casos vacíos antes que el camino feliz.
- **Lo omitido por falta de servicios** (Mongo, Word) corre en la CI de la rama protegida; en local no sustituye la validación del stack completo.

## 10. Calidad estática: ruff y mypy

Todo vive en `pyproject.toml`.

**ruff**

- Versión de Python fijada, líneas de hasta 120 caracteres y reglas `E4, E7, E9, F` (errores reales: imports sin usar, nombres indefinidos, sintaxis).
- Se corre sobre `app tests scripts`.

**mypy**

- `check_untyped_defs` con una **lista explícita de archivos** (tipado gradual).
- **Un módulo nuevo en `app/` se agrega a la lista** y **un archivo borrado o movido se quita**. `verify` falla en ambos casos, porque un archivo que ya no existe rompe mypy completo.
- Las librerías sin tipos (`img2pdf`, `docx2pdf`) se declaran en `[[tool.mypy.overrides]]` con `ignore_missing_imports`, nunca de forma global.
- Meta: sumar módulos sin relajar reglas existentes.

**Tipado y estilo**

- Anotaciones en todas las funciones, incluidas las auxiliares que reciben callables: `_run(operation: Callable[..., T], *args: Any) -> T`.
- `dict[str, Any]` en lugar de `dict` suelto en contratos; `TypedDict` o modelos Pydantic cuando un diccionario viaja entre capas.
- Sin `except Exception: pass` mudos ni `except:` sin tipo (lo comprueba `verify`), salvo en listeners de diagnóstico que nunca deben romper un caso; ahí un comentario explica por qué.
- Docstrings en español que dicen qué hace y por qué, sin repetir el código.

## 11. Contrato con el front

- **Al cambiar una respuesta de la API:** (1) actualiza el schema Pydantic, (2) regenera el OpenAPI que consume el front, (3) corre la comprobación de tipos del front y (4) ajusta sus tipos.
- **Compatibilidad hacia atrás:** campos nuevos opcionales o con valor por defecto en el backend; los registros viejos no los traen.
- **Un estado o tipo nuevo implica cuatro cambios:** su prueba, su etiqueta en el front, su explicación en la referencia de usuario y su entrada en la documentación. Lo desconocido se muestra tal cual, nunca como un valor engañoso.
- **Los errores siempre tienen la forma `{"detail": "texto", "request_id": "..."}`**, también el `404`, el `422` y el `500` (ver el estándar de errores), para que el front los muestre sin casos especiales. El `422` solo nombra los campos a revisar y nunca devuelve el valor enviado.

## 12. Windows, codificación y procesos

- **UTF-8 siempre:** `encoding="utf-8"` al leer y escribir; los procesos hijos con `PYTHONIOENCODING=utf-8` (`py.mjs` ya lo fija); la salida estándar de los scripts se reconfigura a UTF-8 (en Windows es cp1252 por defecto).
- **JSON hacia otro proceso:** `ensure_ascii=False` solo si el lector decodifica UTF-8; ante la duda, `ensure_ascii=True`.
- **Finales de línea:** el repositorio usa `core.autocrlf=true`. No se convierten archivos completos de LF a CRLF ni al revés; el diff muestra solo las líneas que cambiaron.
- **Rutas:** `pathlib.Path` y `resolve()`. Nunca concatenar con `\`; en la documentación siempre con `/`.
- **Procesos hijos:** comando como lista, sin `shell=True` (lo comprueba `verify`), contraseña por variable de entorno, `stderr` unido a `stdout` y árbol completo de procesos terminado en `finally`.
- **Archivos que crecen:** reportes, trazas, capturas y temporales tienen retención. Toda carpeta nueva que crezca con cada ejecución también la necesita.
- **Conversores externos** (Microsoft Word, LibreOffice): se avisa en el README qué se necesita instalar y el error al usuario lo explica.

## 13. Documentación

- **Variable nueva:** va en `.env.example` con comentario y valor por defecto, y en `Settings`. `verify` falla si una de las dos falta.
- **Comportamiento nuevo:** va en la guía que corresponda de `docs/`, enlazada desde `docs/README.md`. Si lo ve quien usa el producto, también en su referencia.
- **README del proyecto:** cómo iniciar (venv, instalar, correr), cómo verificar (`npm run verify`), qué variables existen, qué endpoints hay y qué errores devuelven.
- **Docstrings** en módulos y funciones públicas; el módulo abre con una línea que explica su papel.

## 14. Checklist antes de integrar

- [ ] La rama tiene prefijo válido y los commits son convencionales.
- [ ] El cambio tiene pruebas; si fue un bug, hay una prueba que lo reproduce.
- [ ] El código nuevo tiene 80 % o más de cobertura, revisada con `npm run test:cov`.
- [ ] `npm run verify` termina en verde.
- [ ] Los módulos nuevos de `app/` están en la lista de mypy; los borrados, fuera.
- [ ] Las rutas nuevas tienen autenticación (o excepción justificada), `response_model` o `response_class`, límites y errores documentados con `responses`.
- [ ] Las consultas a Mongo tienen proyección, sin N+1, con `maxTimeMS` y paginación en los listados.
- [ ] Las subidas de archivos tienen tope de tamaño, validación de tipo, nombre de salida seguro y limpieza de temporales aunque falle.
- [ ] Toda operación larga tiene tiempo límite y tope de concurrencia.
- [ ] No hay secretos en código, logs, argumentos ni respuestas, y los datos sensibles están redactados.
- [ ] CORS y valores de ambiente salen de configuración, no del código.
- [ ] Si cambió el contrato: OpenAPI regenerado y tipos del front actualizados.
- [ ] Si hay un estado o tipo nuevo: prueba, etiqueta en el front, referencia y documentación.
- [ ] Las variables nuevas están en `.env.example` y en `Settings`, y el README y `docs/` están al día.
- [ ] La imagen de Docker construye y responde `/health` (`docker compose -f docker-compose.prod.yml up --build`).

## 15. Docker y puertos

- **Archivos:** `Dockerfile` (multi-stage), `.dockerignore` y `docker-compose.prod.yml`. `verify` falla si falta alguno.
- **Imagen:** Python 3.13 slim, solo `requirements.txt` (nada de pruebas ni lint), usuario sin privilegios, `APP_ENV=production` por defecto y healthcheck con Python a `GET /health`. No lleva `tests/`, `docs/`, `.env`, `.venv` ni cachés.
- **Puerto:** dentro del contenedor la API escucha siempre en `0.0.0.0:8000`. `APP_PORT` (en `.env`) es el puerto del host que publica Compose y el de `python App.py` en local; cada proyecto tiene el suyo según la tabla de puertos de los estándares (aquí, 8000).
- **CORS:** el valor por defecto acepta el front en local (5174) y en Docker (8084). En otro despliegue se define `APP_CORS_ORIGINS` con orígenes explícitos.
- **Dependencias de sistema opcionales:** LibreOffice (Word a PDF en Linux) entra solo con `INSTALL_LIBREOFFICE=true`, porque suma cientos de MB.
- **Secretos:** por variables del despliegue; nunca `ARG`, `ENV` ni `COPY` en el Dockerfile.
- **CI:** después de `npm run verify` se construye la imagen y se prueba `/health`; la imagen no vuelve a correr las pruebas.
