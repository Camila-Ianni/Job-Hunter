import json
import os
import urllib.parse
import urllib.request


def request_json(url, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "JobHunterAgent/1.0", "Accept": "application/json", **({"Content-Type": "application/json"} if body else {})})
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.loads(response.read())


def search_adzuna(query, location):
    app_id, key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
    if not (app_id and key):
        return []
    country = os.getenv("ADZUNA_COUNTRY", "ar")
    params = urllib.parse.urlencode({"app_id": app_id, "app_key": key, "results_per_page": 20, "what": query, "where": location, "content-type": "application/json"})
    data = request_json(f"https://api.adzuna.com/v1/api/jobs/{country}/search/1?{params}")
    return [dict(source="Adzuna", external_id=str(j.get("id", "")), title=j.get("title", ""), company=(j.get("company") or {}).get("display_name", ""), location=(j.get("location") or {}).get("display_name", location), description=j.get("description", ""), url=j.get("redirect_url", ""), employment_type="", posted_at=j.get("created", "")) for j in data.get("results", [])]


def search_jooble(query, location):
    key = os.getenv("JOOBLE_API_KEY")
    if not key:
        return []
    endpoint = os.getenv("JOOBLE_ENDPOINT", "https://jooble.org/api").rstrip("/")
    data = request_json(f"{endpoint}/{urllib.parse.quote(key)}", {"keywords": query, "location": location, "page": "1"})
    return [dict(source="Jooble", external_id=str(j.get("id", "")), title=j.get("title", ""), company=j.get("company", ""), location=j.get("location", location), description=j.get("snippet", ""), url=j.get("link", ""), employment_type=j.get("type", ""), posted_at=j.get("updated", "")) for j in data.get("jobs", [])]


def search_all(profile):
    roles = profile.get("target_roles", [])
    locations = profile.get("locations", [])
    # Bound calls to keep an interactive manual search responsive.
    places = locations or ["Argentina"]
    queries = [(role, place) for role in roles for place in places][:8]
    found, errors = [], []
    for role, location in queries:
        for name, fn in (("Adzuna", search_adzuna), ("Jooble", search_jooble)):
            try:
                found.extend(fn(role, location))
            except Exception as e:
                errors.append(f"{name} ({role}): {e}")
    return found, errors
