# Informe de pruebas

Fecha: 2026-11-30. Segunda revisión final. No se usaron credenciales y no se hicieron búsquedas contra proveedores reales.

## Verificado

- `python3 -m unittest discover -s tests -v`: **32 tests, OK**. Incluye API/handlers, scoring, deduplicación, migración, persistencia SQLite, concurrencia, fixtures, credenciales, errores HTTP, timeout y validación regional de Jooble.
- `python3 -m py_compile main.py job_hunter/*.py tests/*.py`: OK.
- JavaScript inline extraído de `main.py`, `node --check`: OK. Playwright/browser automation no está disponible; no se afirma inspección visual.
- `.gitignore` probado con `git check-ignore -v` en un repo descartable para SQLite, WAL/SHM, ZIP, bytecode, `.venv`, `.env`, logs y temporales. El workspace real no contiene `.git`; la rama remota se verificó mediante GitHub API.
- Antes de insertar datos de auditoría, la base local existía, conservaba `jobs`/`app_meta` y contenía cero filas. No se borraron filas preexistentes.
- En una ventana anterior de esta revisión, la instancia activa en `127.0.0.1:8765` respondió HTTP 200 para `GET /`, `/api/status`, `/api/stats`, `/api/jobs` y `POST /api/search`. La búsqueda devolvió `{found:0, added:0}` y estados `missing_credentials` para ambos proveedores. No hubo `ERR_EMPTY_RESPONSE` en esas peticiones. Una repetición posterior de las mismas llamadas terminó con curl exit 7 (conexión rechazada) para todas; por ello el servidor TCP está documentado como intermitente y no se declara estable de forma sostenida.
- La prueba de persistencia HTTP creó una fila etiquetada `__AUDIT_PERSISTENCE_CHECK__`, la listó, actualizó a `review` y otro proceso SQLite leyó ese estado desde la DB local. Se quitó únicamente esa fila de auditoría; la DB volvió a cero ofertas.

## Límites y resultados no verificados

- Dos requests con JSON malformado/cuerpo inesperado devolvieron HTTP 400; `curl --fail` dio exit 22 y suprimió el body. El test de handler offline confirma el JSON de error. La ruta desconocida tiene test offline 404; durante una llamada curl paralela dio exit 7, por lo que no se cuenta como smoke TCP aprobado.
- El servidor no se reinició. El proceso activo identificado fue PID 81298 con cwd del proyecto; el sandbox denegó `kill -0` con `Operation not permitted` y `bind()` Python también está denegado. Otro listener IPv6 del puerto 8765 es PID 31176 con cwd `/Users/cami/Desktop/3d`; quedó intacto. Por ello, **persistencia después del reinicio real sigue sin verificar**.
- El proceso activo no recargó los últimos cambios de configuración/connector hechos en disco; requieren restart. La validación HTTP corresponde a la versión cargada antes de esos cambios, aunque la app API respondía correctamente.
- Jooble: se verificó el portal regional oficial `https://ar.jooble.org/api/about`. Su POST de búsqueda con clave no se pudo ejecutar. Adzuna y Jooble no tienen claves configuradas.
- No se hizo prueba visual ni revisión de consola de navegador: Playwright no está instalado y no hay browser automation disponible.

## Automatización del PR

Se añadió `.github/workflows/tests.yml`. El check `unit-and-syntax` se ejecutó en GitHub para el commit final publicado y terminó `completed/success` (dos ejecuciones reportadas por la API).
