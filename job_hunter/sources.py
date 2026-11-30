"""Official job API connectors with bounded timeouts and isolated source failures."""
from __future__ import annotations

import hashlib
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

TIMEOUT_SECONDS = 8
MAX_RESPONSE_BYTES = 5_000_000
HTTP_MESSAGES = {400: "La fuente rechazó los parámetros de búsqueda.", 401: "La fuente rechazó las credenciales.", 403: "La cuenta no tiene permiso para consultar esta fuente.", 404: "No se encontró el endpoint de búsqueda.", 429: "La fuente alcanzó el límite de consultas; intentá más tarde."}
ADZUNA_COUNTRIES = {"gb", "us", "at", "au", "be", "br", "ca", "ch", "de", "es", "fr", "in", "it", "mx", "nl", "nz", "pl", "sg", "za"}


def is_configured(value):
    value = (value or "").strip().lower()
    return bool(value) and value not in {"replace_me", "your_app_id", "your_app_key", "your_api_key", "changeme"} and not value.startswith("replace_")


class ConnectorError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def request_json(url, data=None, timeout=TIMEOUT_SECONDS):
    body = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "JobHunterAgent/1.0", "Accept": "application/json", **({"Content-Type": "application/json"} if body else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            payload = response.read(MAX_RESPONSE_BYTES + 1)
            if len(payload) > MAX_RESPONSE_BYTES:
                raise ConnectorError("La respuesta de la fuente supera el tamaño permitido.")
        result = json.loads(payload.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        status = exc.code
        message = HTTP_MESSAGES.get(status, "La fuente devolvió un error del servidor." if status >= 500 else "La fuente rechazó la consulta.")
        exc.close()
        raise ConnectorError(f"HTTP {status}: {message}", status) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", None)
        if isinstance(reason, TimeoutError) or isinstance(exc, TimeoutError):
            raise ConnectorError("Tiempo de espera agotado al consultar la fuente.") from None
        raise ConnectorError("No se pudo conectar con la fuente.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ConnectorError("La fuente devolvió una respuesta JSON inválida.") from None
    return result


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _valid_job_url(value):
    value = _text(value)
    try:
        parts = urllib.parse.urlsplit(value)
        return parts.scheme in {"https", "http"} and bool(parts.hostname) and not any(c in value for c in "\r\n\t")
    except ValueError:
        return False


def _identity(job):
    return hashlib.sha256((job.get("url", "") + "|" + job.get("title", "") + "|" + job.get("company", "")).encode("utf-8")).hexdigest()[:24]


def extract_requirements(description):
    required, preferred = [], []
    for sentence in re.split(r"(?<=[.!?;\n])", _text(description)):
        value = sentence.strip(" -\t\r\n")
        if not value:
            continue
        lower = value.lower()
        if any(x in lower for x in ("preferred", "desirable", "nice to have", "a plus", "deseable", "valor", "será un plus")):
            preferred.append(value)
        elif any(x in lower for x in ("required", "must have", "minimum", "at least", "requerido", "obligatorio", "excluyente", "indispensable", "mínimo", "minimo", "al menos")):
            required.append(value)
    return required, preferred


def _normalize_adzuna(item, fallback_location):
    if not isinstance(item, dict):
        return None
    company = item.get("company") if isinstance(item.get("company"), dict) else {}
    location = item.get("location") if isinstance(item.get("location"), dict) else {}
    job = {"source": "Adzuna", "external_id": _text(str(item.get("id", ""))), "title": _text(item.get("title")),
           "company": _text(company.get("display_name")), "location": _text(location.get("display_name")) or fallback_location,
           "description": _text(item.get("description")), "url": _text(item.get("redirect_url")),
           "employment_type": _text(item.get("contract_type")), "posted_at": _text(item.get("created")),
           "salary": item.get("salary_min") if isinstance(item.get("salary_min"), (int, float)) else None}
    job["required"], job["preferred"] = extract_requirements(job["description"])
    return job if job["title"] and _valid_job_url(job["url"]) else None


def _normalize_jooble(item, fallback_location):
    if not isinstance(item, dict):
        return None
    job = {"source": "Jooble", "external_id": _text(str(item.get("id", ""))), "title": _text(item.get("title")),
           "company": _text(item.get("company")), "location": _text(item.get("location")) or fallback_location,
           "description": _text(item.get("snippet")), "url": _text(item.get("link")),
           "employment_type": _text(item.get("type")), "posted_at": _text(item.get("updated")),
           "salary": _text(item.get("salary"))}
    job["required"], job["preferred"] = extract_requirements(job["description"])
    return job if job["title"] and _valid_job_url(job["url"]) else None


def _adzuna_config():
    app_id, key = os.getenv("ADZUNA_APP_ID", "").strip(), os.getenv("ADZUNA_APP_KEY", "").strip()
    if not is_configured(app_id) or not is_configured(key):
        return None, "Faltan ADZUNA_APP_ID y/o ADZUNA_APP_KEY."
    country = os.getenv("ADZUNA_COUNTRY", "").strip().lower()
    if not country:
        return None, "ADZUNA_COUNTRY debe configurarse explícitamente; Adzuna no ofrece un mercado de Argentina (ar)."
    if country not in ADZUNA_COUNTRIES:
        return None, f"Adzuna no ofrece el mercado '{country.upper()}'. Configurá uno admitido: {', '.join(sorted(ADZUNA_COUNTRIES))}."
    return (app_id, key, country), None


def _jooble_config():
    key = os.getenv("JOOBLE_API_KEY", "").strip()
    if not is_configured(key):
        return None, "Falta JOOBLE_API_KEY."
    endpoint = os.getenv("JOOBLE_ENDPOINT", "").strip().rstrip("/")
    if not endpoint:
        return None, "JOOBLE_ENDPOINT debe configurarse con el dominio regional oficial terminado en /api."
    try:
        parsed = urllib.parse.urlsplit(endpoint)
        hostname = (parsed.hostname or "").lower()
        regional_host = hostname == "jooble.org" or re.fullmatch(r"[a-z]{2}\.jooble\.org", hostname)
        if (parsed.scheme != "https" or not regional_host or parsed.username or parsed.password
                or parsed.port not in (None, 443) or parsed.query or parsed.fragment
                or parsed.path.rstrip("/") != "/api"):
            raise ValueError
    except ValueError:
        return None, "JOOBLE_ENDPOINT debe ser HTTPS, usar jooble.org o un dominio regional de dos letras, puerto 443 y ruta /api."
    return (key, endpoint), None


def search_adzuna(query, location, transport=request_json):
    config, error = _adzuna_config()
    if error:
        raise ConnectorError(error)
    app_id, key, country = config
    params = urllib.parse.urlencode({"app_id": app_id, "app_key": key, "results_per_page": 20, "what": query, "where": location, "content-type": "application/json"})
    data = transport(f"https://api.adzuna.com/v1/api/jobs/{country}/search/1?{params}")
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise ConnectorError("Adzuna devolvió un formato de resultados no válido.")
    normalized = [_normalize_adzuna(item, location) for item in data["results"]]
    return [j for j in normalized if j]


def search_jooble(query, location, transport=request_json):
    config, error = _jooble_config()
    if error:
        raise ConnectorError(error)
    key, endpoint = config
    data = transport(f"{endpoint}/{urllib.parse.quote(key, safe='')}", {"keywords": query, "location": location, "page": "1"})
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise ConnectorError("Jooble devolvió un formato de resultados no válido.")
    normalized = [_normalize_jooble(item, location) for item in data["jobs"]]
    for job in normalized:
        if job and not job["external_id"]:
            job["external_id"] = _identity(job)
    return [j for j in normalized if j]


def search_all(profile, connector_map=None):
    connectors = connector_map or {"Adzuna": search_adzuna, "Jooble": search_jooble}
    places = profile.get("locations") or ["Argentina"]
    roles = [str(x) for x in profile.get("target_roles", [])]
    selected = []
    for hint in ("functional analyst", "qa", "backend developer", "application support"):
        match = next((role for role in roles if hint in role.lower()), None)
        if match and match not in selected:
            selected.append(match)
    for role in roles:
        if len(selected) >= 4:
            break
        if role not in selected:
            selected.append(role)
    queries = [(role, str(places[i % len(places)])) for i, role in enumerate(selected)]
    jobs, sources = [], {}
    for name, fn in connectors.items():
        if name == "Adzuna" and fn is search_adzuna: _, config_error = _adzuna_config()
        elif name == "Jooble" and fn is search_jooble: _, config_error = _jooble_config()
        else: config_error = None
        if config_error:
            state = "configuration_error" if not config_error.startswith("Falta") else "missing_credentials"
            sources[name] = {"status": state, "message": config_error, "found": 0}
            continue
        found, errors = [], []
        with ThreadPoolExecutor(max_workers=min(4, max(1, len(queries)))) as pool:
            futures = {pool.submit(fn, role, location): role for role, location in queries}
            for future in as_completed(futures):
                try:
                    result = future.result()
                    if not isinstance(result, list):
                        raise ConnectorError(f"{name} devolvió resultados inválidos.")
                    found.extend(job for job in result if isinstance(job, dict))
                except ConnectorError as exc:
                    errors.append(str(exc))
                except Exception:
                    errors.append(f"{name} tuvo un error inesperado al consultar una búsqueda.")
        # Same advertisement across query variants is deduplicated before persistence.
        unique = {}
        for job in found:
            key = job.get("url") or _identity(job)
            unique.setdefault(key, job)
        found = list(unique.values())
        jobs.extend(found)
        sources[name] = {"status": "error" if errors and not found else "partial" if errors else "ok", "message": "; ".join(dict.fromkeys(errors)) if errors else "", "found": len(found)}
    return jobs, sources
