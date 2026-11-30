# Changelog de reparación

## 2026-11-30 — estabilización de API, SQLite y fuentes

- Se identificó que la conexión SQLite global se usaba desde hilos HTTP distintos, causa directa de fallos de request sin respuesta. Ahora cada operación crea/cierra su conexión y usa transacción.
- Se unificó el formato JSON de la API, se implementó `/api/status`, validación de datos/URL, errores 400/404/500/502, ruta HEAD simple y logging sin query strings.
- Se añadió timeout y presentación de errores en el frontend, estado de búsqueda y fuente, orden/filtros y mensajes de resultado.
- Se aislaron fallos Adzuna/Jooble, se normalizan resultados con URL HTTP(S), se acotó el tamaño de respuesta y se documentaron las diferencias de mercado.
- La configuración de Adzuna rechaza `ar` y no elige mercado implícito. Jooble requiere endpoint regional explícito y credenciales.
- Se reemplazó el scoring por coincidencias explícitas y explicables; distingue deseables de requisitos obligatorios y no inventa experiencia.
- Se añadieron fixtures y 27 pruebas offline en la primera revisión; no se usaron ofertas ficticias en la base ni en el dashboard.
- `.gitignore` excluye bytecode, entorno, secretos, SQLite y ZIP legado. El SQLite local se preserva.

## Publicación y ejecución pendiente

- La carpeta local no tiene `.git` escribible y Git directo no pudo resolver GitHub; se creó la rama por API, con commit `2cf38ec884a964937a64e25477f1aadb3708aaff`, y el [PR #1](https://github.com/Camila-Ianni/Job-Hunter/pull/1). `main` no se cambió.
- El PR deja de rastrear DB local, bytecode y ZIP legado. `data/job_hunter.db` y `job_hunter_agent.zip` permanecen en el directorio local; no se borraron.
- El PID 78967 de la auditoría anterior ya no estaba activo. En esta revisión se encontró una nueva instancia de Job Hunter (PID 81298, cwd del proyecto) y otro proceso PID 31176 (cwd `/Users/cami/Desktop/3d`) compartiendo el puerto IPv6; este segundo proceso se dejó intacto.

## 2026-11-30 — segunda revisión del PR

- `.env.example` deja Adzuna sin credenciales ni país `ar`; el conector exige un mercado explícito y rechaza Argentina antes de la llamada.
- El portal oficial `ar.jooble.org/api/about` existe. El endpoint de búsqueda autenticado no se probó sin clave. El conector exige `JOOBLE_ENDPOINT` explícito y valida HTTPS, puerto 443, ruta `/api` y host regional válido.
- `.gitignore` cubre SQLite/WAL/SHM, ZIP, `.pyc`, entornos virtuales, `.env`, logs y temporales.
- Se añadieron tests para timeout, endpoints Jooble no confiables, país Adzuna ausente y JSON malformado en `/api/search`.
- Se añadió `.github/workflows/tests.yml` para tests y sintaxis Python/JavaScript en cada push/PR.
- La instancia activa respondió por TCP en las rutas documentadas; la prueba de persistencia tras reinicio real sigue pendiente. El informe de tests registra los límites y resultados exactos.

- Resultado final de esta revisión: 32 tests; ver `docs/TEST_REPORT.md`. Se añadió workflow CI.
