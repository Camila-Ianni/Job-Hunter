# Contrato de API local

Base URL: `http://127.0.0.1:8765`. Todos los endpoints `/api/*` aceptan y devuelven JSON UTF-8. No hay CORS ni proxy frontend. Las respuestas exitosas usan `{"ok":true,"data":...}`. Los errores usan `{"ok":false,"error":{"code":"...","message":"...","details":{...}}}`; `details` puede omitirse.

## Rutas

| Método y ruta | Uso | Éxito | Errores habituales |
|---|---|---|---|
| `GET /` | Dashboard HTML servido por el mismo proceso. | `200 text/html` | `500` si falla el render/lectura. |
| `GET /api/status` | Estado/configuración de fuentes y `last_search`. | `200`, `data.sources`, `data.last_search` | `500` |
| `GET /api/stats` | Conteos por `new`, `saved`, `review`, `applied`, `discarded` y `total`. | `200` | `500` |
| `GET /api/jobs?status=&min=0&order=score` | Ofertas, filtro de estado/puntaje, orden `score` o `recent`. | `200`, `data` es array | `400 invalid_status`, `invalid_minimum`, `invalid_order`; `500` |
| `POST /api/search` | Busca en conectores habilitados, registra estados y última ejecución. No acepta parámetros. | `200`, datos `{found,added,sources,last_search}`; `sources` identifica `ok`, `partial`, `error`, `configuration_error` o `missing_credentials`. | `400 invalid_json/invalid_search_body`; `502 sources_unavailable` si todos los configurados fallaron; `500` interno. Sin claves: `200` con estados missing y cero resultados, nunca datos simulados. |
| `POST /api/jobs` | Alta manual. | `201` nuevo, `200` duplicado; `{added,duplicate}` | `400 invalid_json`, `invalid_title`, `invalid_field`, `invalid_url`; `500` |
| `POST /api/jobs/{id}` | Cambia estado. JSON `{ "status": "new\|saved\|review\|applied\|discarded" }`. | `200`, `{id,status}` | `400 invalid_json/invalid_status`, `404 job_not_found`, `500` |

Los cuerpos POST están limitados a 1 MB. Título: hasta 300 caracteres; empresa: 300; ubicación: 500; descripción: 50.000; URL: 2.048. Las URL externas manuales solo admiten HTTP/HTTPS con hostname válido. La salida de ofertas del dashboard se escapa antes de insertar HTML.

## Fuente y error parcial

Cada conector tiene timeout de 8 segundos. Los mensajes no incluyen credenciales. Adzuna usa `GET /v1/api/jobs/{country}/search/1`; su esquema oficial no contiene `ar`, y queda deshabilitado por defecto. Jooble usa `POST https://{dominio-regional}/api/{api_key}` con `{keywords,location,page}`; se valida HTTPS, puerto 443, ruta `/api` y host raíz o subdominio regional de dos letras. El portal de registro de Argentina (`ar.jooble.org/api/about`) fue verificado; la petición autenticada de búsqueda no se probó sin clave.

`/api/status` no hace búsquedas. Expone credenciales como booleano/estado y última búsqueda, nunca el valor secreto. Distingue `missing_credentials` de `configuration_error`.
