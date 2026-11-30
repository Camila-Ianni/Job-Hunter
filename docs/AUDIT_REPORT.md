# Auditoría técnica — Job Hunter

Fecha: 2026-11-30. Alcance: árbol local, proceso activo, contrato HTTP, persistencia, fuentes, scoring y pruebas offline. No se inspeccionaron credenciales ni se hicieron llamadas de búsqueda reales.

## Aplicación encontrada

- El directorio de trabajo es `/Users/cami/Desktop/Job Hunter Agent`. No contiene `.git`; por eso no había rama ni diff local que consultar.
- La rama GitHub `main` estaba en `848540964d0b84c0f9499d9ab6748a482df32f1c` al comenzar la auditoría. El árbol remoto y los archivos raíz presentes correspondían a la variante Python estándar de `main.py`; el directorio local no era un checkout Git, de modo que la comparación de historial local no era posible. Se publicó la reparación en la rama `repair/stabilize-jobhunter` y en el [PR #1](https://github.com/Camila-Ianni/Job-Hunter/pull/1), sin modificar `main`.
- `ps` y `lsof` identificaron el PID 81298 ejecutando `python main.py` con cwd en este directorio. Esa aplicación usa el HTML inline de `main.py`, servidor `ThreadingHTTPServer` en `127.0.0.1:8765`; no sirve un frontend separado ni usa proxy de desarrollo.
- El `job_hunter_agent.zip` publicado contiene una copia anterior Flask, rutas HTML (`/refresh`, `/status/...`) y puerto 5000. No es la entrada en ejecución. El puerto 5000 respondía como servicio AirTunes de macOS, no como Job Hunter.
- El `HEAD /` dirigido al proceso activo respondió HTTP 501 porque el handler anterior no implementaba `HEAD`. El código reparado incluye ambas rutas.
- El repositorio remoto también versionaba `data/job_hunter.db` (12 KB, cero filas al auditar) y archivos `.pyc`. Se preservó el archivo SQLite local; la rama de reparación debe excluirlos del control de versiones.

## Causa principal de `ERR_EMPTY_RESPONSE`

`main.py` creaba una única instancia global de `Store` al importar el módulo. `ThreadingHTTPServer` ejecuta cada request en un hilo distinto; `Store` conservaba una conexión SQLite creada en el hilo principal, con `check_same_thread=True` por defecto. Al leer `/api/stats` o `/api/jobs`, SQLite lanzaba `ProgrammingError`. Los handlers anteriores no capturaban la excepción ni completaban una respuesta HTTP, por lo que el navegador podía ver `ERR_EMPTY_RESPONSE` y `Failed to fetch`. `/api/search` también usaba esa conexión al guardar resultados.

La implementación reparada abre y cierra una conexión SQLite por operación, configura WAL y busy timeout, y agrupa cada escritura en una transacción. Pruebas concurrentes ejercitan las escrituras y la unicidad.

## Frontend y API

El dashboard activo estaba embebido en `main.py`; los endpoints publicados eran `GET /api/jobs`, `GET /api/stats`, `POST /api/search`, `POST /api/jobs` y `POST /api/jobs/{id}`. No existía `GET /api/status`. La ruta añadida devuelve estado de conectores y última búsqueda. El frontend usa las rutas con timeout, control de excepciones y mensajes visibles.

En esta segunda revisión, peticiones TCP reales a la instancia que ya estaba activa devolvieron 200 para `/`, `/api/status`, `/api/stats`, `/api/jobs` y `POST /api/search` sin credenciales. No fue posible reiniciar el proceso tras cambiar conectores/configuración: el sandbox denegó la señal y `bind()` local. Por tanto las llamadas TCP probaron el código previamente cargado, mientras que los 32 tests offline probaron el árbol fuente actual.

## Persistencia y seguridad

- La base activa estaba vacía. La migración es aditiva; no elimina filas ni reemplaza la base local.
- Los logs incluyen fecha, ruta sin query string, status y stack trace en errores internos. No imprimen perfil, payloads ni claves.
- Las URLs deben ser HTTP/HTTPS válidas; el dashboard escapa HTML y solo crea enlaces externos con esos esquemas.
- El envío automático sigue desactivado.
- El proveedor Adzuna documenta un enum de mercados que no incluye Argentina (`ar`). `.env.example` lo deja sin credenciales ni país por defecto; el conector exige seleccionar explícitamente un mercado admitido. El portal regional de registro de Jooble Argentina existe; el endpoint autenticado `/api/{key}` se valida estructuralmente pero no se ha probado sin clave.
- `.gitignore` cubre SQLite y sus WAL/SHM, ZIP, bytecode, entornos virtuales, `.env`, logs y temporales. El PR excluye DB, ZIP y `.pyc`; la DB local permanece en el workspace y tenía cero filas antes de esta revisión.

## Cambios aplicados

- Contrato JSON uniforme, validación de parámetros, códigos HTTP, ruta `/api/status`, timeout de frontend, control de fallos de fuente y logging.
- Store SQLite por operación, transacciones, WAL, índices y migración aditiva.
- Conectores con validación de credenciales/mercado, timeout, errores HTTP legibles, respuesta acotada y normalización.
- Deduplicación por URL canonizada (parámetros de seguimiento excluidos) o datos normalizados.
- Scoring explícito y conservador con alertas para requisitos obligatorios; el inglés sin mención aporta un valor neutral.
- Fixtures y 32 pruebas automatizadas offline en la revisión final.

## Límites de esta auditoría

No se pudieron ejecutar llamadas a APIs reales porque faltan claves. Se probó el HTTP real de una instancia activa, pero no pudo reiniciarse para cargar los últimos cambios; tampoco se verificó persistencia después del reinicio del servidor ni se hizo inspección visual con navegador. Ver `TEST_REPORT.md` para separar lo verificado y lo pendiente.
