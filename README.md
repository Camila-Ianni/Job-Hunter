# Job Hunter Agent

Primera versión local para buscar ofertas, puntuarlas, quitar duplicados y revisar todo desde un dashboard. No envía postulaciones ni accede a cuentas externas.

## Inicio rápido

Requiere Python 3.11 o superior. No necesita paquetes externos.

```sh
python3 main.py
```

Abrí <http://127.0.0.1:8765>. La base SQLite se crea en `data/job_hunter.db`. Para permitir búsquedas reales configurá las claves descritas en `.env.example` como variables de entorno y reiniciá el servidor. También podés cargar ofertas manualmente desde el dashboard.

## Búsqueda

Los conectores consultan Adzuna y Jooble solo cuando tienen credenciales. Adzuna requiere `ADZUNA_APP_ID` y `ADZUNA_APP_KEY`; Jooble requiere `JOOBLE_API_KEY`. Se buscan los roles y ubicaciones configurados en `profile/candidate.json`. LinkedIn no se scrapea ni automatiza. Las ofertas de terceros se guardan con su enlace de origen.

## Scoring

Puntuación heurística explicable de 0 a 100 según tecnologías (25), formación y análisis funcional (20), seniority (15), rol objetivo (15), inglés (10), ubicación/modalidad (10) y horario (5). Requisitos excluyentes de seniority reducen el resultado y quedan señalados. Revisá siempre los requisitos originales antes de postularte.

## Perfil

Editá `profile/candidate.json` con información verificada. La información inicial representa únicamente lo que se incluyó en la especificación del proyecto; completá contacto, historial, proyectos y disponibilidad antes de usarlo para generar documentos.

## Estado

Esta versión incluye perfil persistente, conectores de búsqueda API, normalización y deduplicación, match score, base SQLite, filtros de dashboard y actualización manual del estado. Adaptación de CV, Gmail y envío de postulaciones quedan para las siguientes fases.
