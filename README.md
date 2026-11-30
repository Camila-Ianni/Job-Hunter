# Job Hunter

Dashboard local para recopilar ofertas, puntuar coincidencias, deduplicar y dar seguimiento manual. La aplicación no envía postulaciones ni conecta a Gmail.

## Requisitos

Python 3.10 o superior. El núcleo usa solo la biblioteca estándar.

## Instalación y ejecución

```sh
python3 -m venv .venv
source .venv/bin/activate
cp .env.example .env
# Editá .env y candidate.json con datos verificados.
python main.py
```

Abrí <http://127.0.0.1:8765>. Ese es el puerto histórico de la versión activa. Se puede configurar mediante `JOB_HUNTER_HOST` y `JOB_HUNTER_PORT`.

La base se crea automáticamente en `data/job_hunter.db`; los datos no se eliminan al reiniciar. Está excluida de Git.

## Fuentes

- **Jooble:** el portal regional argentino de registro está en `https://ar.jooble.org/api/about`; el ejemplo apunta a `https://ar.jooble.org/api`. La documentación indica claves regionales. La existencia del portal fue verificada, pero la búsqueda POST no se comprobó sin una clave. Completá la clave solo cuando Jooble la habilite.
- **Adzuna:** queda desactivado en `.env.example` porque la API oficial no incluye el mercado `ar`. Cambiar a otro país buscaría ese mercado y no devolvería automáticamente empleos argentinos.

El dashboard muestra por separado credenciales ausentes y errores de configuración. Jooble exige que se configure el endpoint regional; el código no usa un endpoint predeterminado implícito.

La búsqueda manual del dashboard consulta proveedores configurados en paralelo, guarda solo respuestas normalizadas con URL verificable y sigue procesando el otro proveedor si uno falla. Sin claves no inventa resultados: indica que faltan credenciales. LinkedIn no se scrapea ni automatiza.

## Perfil y compatibilidad

Editá `profile/candidate.json`. Los puntajes explican coincidencias de tecnologías, formación, seniority, rol, inglés, ubicación/modalidad y jornada. Requisitos explícitos de experiencia o idioma incompatibles limitan el puntaje y aparecen como alertas. La aplicación no genera experiencia ni certificaciones a partir de palabras de una oferta.

## Contrato y pruebas

El contrato de API está documentado en [docs/API_CONTRACT.md](docs/API_CONTRACT.md). Ejecutá las pruebas offline con fixtures:

```sh
python -m unittest discover -s tests -v
```

La prueba de conectores nunca llama los servicios reales ni necesita credenciales.

GitHub Actions ejecuta tests y sintaxis Python/JavaScript en cada push y pull request.

## Estado de esta versión

Incluye dashboard, búsqueda API, SQLite, deduplicación, scoring, estados manuales y registro de última búsqueda. Adaptación de CV, generación DOCX/PDF, Gmail OAuth, seguimiento de correo, fuentes públicas adicionales y calendario de búsquedas quedan pendientes. Las postulaciones siempre requieren acción humana.
