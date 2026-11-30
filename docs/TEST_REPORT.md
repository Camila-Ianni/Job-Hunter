# Informe de pruebas

Fecha: 2026-11-30. No se usaron claves de proveedores y no se enviaron solicitudes a APIs reales.

## Resultados ejecutados

| Verificación | Resultado |
|---|---|
| `python3 -m unittest discover -s tests -q` y entorno virtual limpio | **27 pruebas OK** (scoring, fixtures de Adzuna/Jooble, manejo HTTP, contrato de handlers, SQLite/migración, duplicados y escrituras concurrentes). |
| `python3 -m py_compile main.py job_hunter/*.py tests/*.py` | OK después de los cambios finales. |
| Sintaxis del JavaScript inline | Extraído de `main.py`; `node --check` OK. |
| Dependencias runtime | Solo biblioteca estándar; no hay `requirements.txt` necesario para la aplicación activa. |
| Inicialización SQLite en archivo temporal | OK; al reabrir conserva fila y `last_search`. Migración de esquema anterior conserva ID, fila y estado. |
| Contrato HTML/API en handlers offline | GET `/`, `/api/status`, `/api/stats`, `/api/jobs`; POST `/api/search`, `/api/jobs`, `/api/jobs/{id}`; validación 400, rutas 404, duplicados y concurrencia cubiertos sin red externa. |
| Respuestas de fixtures | Adzuna y Jooble normalizadas; descarta URL `javascript:`, rechaza forma malformada y conserva estado independiente por fuente. |
| HTTP del proveedor | 400, 401, 403, 404, 429 y 500 traducidos a mensajes sin repetir URL/API key. |

## Pruebas de entorno restringidas

- Al intentar enlazar `ThreadingHTTPServer` en el harness, Python devolvió `PermissionError: [Errno 1] Operation not permitted`. El sandbox también rechazó conexiones Python al loopback. Por eso las rutas se probaron instanciando el mismo `BaseHTTPRequestHandler` con sockets simulados en memoria; no se ocultó ni se marcó como smoke TCP real.
- Se inspeccionó el proceso anterior PID 78967 y se obtuvo `HEAD /` HTTP 501 del servidor en 8765. Ese proceso cargó el módulo anterior y no puede adoptar cambios en disco sin reiniciar.
- Llamadas GET `/api/stats` y POST `/api/search` contra ese proceso terminaron ambas en curl exit 52 `Empty reply from server`, reproduciendo exactamente el síntoma reportado. Esto es evidencia del runtime antiguo; el handler reparado queda cubierto offline, pero aún no fue desplegado en ese PID.
- No se detuvo ese proceso porque el sandbox no permite iniciar un reemplazo en el puerto. Por lo tanto, queda pendiente reiniciar Job Hunter fuera de este sandbox y volver a golpear los endpoints sobre TCP para confirmar persistencia después del reinicio.
- No se pudieron llamar Adzuna o Jooble: no hay `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` ni `JOOBLE_API_KEY`. El comportamiento sin claves sí está cubierto en pruebas offline.
- No se encontró una instalación de Playwright ni una herramienta de navegador habilitada para este workspace; no se afirma una validación visual.
- La rama `repair/stabilize-jobhunter` y el [PR #1](https://github.com/Camila-Ianni/Job-Hunter/pull/1) contienen esta reparación. No se hizo merge.

## Próximo smoke test al reiniciar localmente

1. Activar el entorno de Python y ejecutar `python main.py`.
2. Abrir `http://127.0.0.1:8765`, comprobar estado de fuentes y guardar una oferta manual.
3. Reiniciar el proceso y verificar que la oferta y `last_search` persistan.
4. Configurar una clave Jooble regional válida y comprobar una búsqueda real. Adzuna no tiene mercado `ar` en su enum oficial; validar con otra fuente o mercado compatible.
