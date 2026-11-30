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

## Pendiente de publicación/ejecución

El directorio compartido no tiene metadata `.git` escribible y el sandbox denegó `git init` ahí; `git fetch` en `/private/tmp` tampoco resolvió `github.com`. No se creó commit, rama ni Pull Request. La base remota contiene bytecode/SQLite/ZIP que deben retirarse del árbol de la rama de reparación conservando la DB de trabajo. El servidor viejo PID 78967 aún debe reiniciarse fuera del sandbox.
