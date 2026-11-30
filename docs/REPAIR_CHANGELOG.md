# Changelog de reparación

## 2026-11-30 — estabilización de API, SQLite y fuentes

- Se identificó que la conexión SQLite global se usaba desde hilos HTTP distintos, causa directa de fallos de request sin respuesta. Ahora cada operación crea/cierra su conexión y usa transacción.
- Se unificó el formato JSON de la API, se implementó `/api/status`, validación de datos/URL, errores 400/404/500/502, ruta HEAD simple y logging sin query strings.
- Se añadió timeout y presentación de errores en el frontend, estado de búsqueda y fuente, orden/filtros y mensajes de resultado.
- Se aislaron fallos Adzuna/Jooble, se normalizan resultados con URL HTTP(S), se acotó el tamaño de respuesta y se documentaron las diferencias de mercado.
- Se corrigió la configuración por defecto de Jooble para Argentina y se rechaza el mercado `ar` de Adzuna antes de enviar una llamada inválida.
- Se reemplazó el scoring por coincidencias explícitas y explicables; distingue deseables de requisitos obligatorios y no inventa experiencia.
- Se añadieron fixtures y 27 pruebas offline; no se usaron ofertas ficticias en la base ni en el dashboard.
- `.gitignore` excluye bytecode, entorno, secretos, SQLite y ZIP legado. El SQLite local se preserva.

## Publicación y ejecución pendiente

- La carpeta local no tiene `.git` escribible y Git directo no pudo resolver GitHub; se creó la rama por API, con commit `2cf38ec884a964937a64e25477f1aadb3708aaff`, y el [PR #1](https://github.com/Camila-Ianni/Job-Hunter/pull/1). `main` no se cambió.
- El árbol de la rama deja de rastrear DB local, bytecode y ZIP legado. `data/job_hunter.db` y `job_hunter_agent.zip` permanecen en el directorio local; no se borraron.
- El servidor viejo PID 78967 aún debe reiniciarse fuera del sandbox para cargar la versión reparada.
