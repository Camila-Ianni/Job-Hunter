"""Explainable, conservative job-to-profile scoring."""
from __future__ import annotations

import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


ROLE_SYNONYMS = {
    "functional analyst": ("functional analyst", "analista funcional"),
    "business analyst": ("business analyst", "analista de negocio", "analista business"),
    "qa analyst": ("qa analyst", "analista qa", "qa tester", "tester qa"),
    "backend developer": ("backend developer", "desarrollador backend", "php developer", "desarrollador php"),
    "it analyst": ("it analyst", "analista it", "analista de sistemas"),
    "application support": ("application support", "soporte de aplicaciones", "soporte técnico", "soporte tecnico"),
}
LEVEL_JUNIOR = ("junior", "jr.", "trainee", "internship", "intern", "pasante", "becario", "sin experiencia", "entry level")
LEVEL_SENIOR = ("senior", "sr.", "lead", "principal")
TRACKING_PARAMS = {"fbclid", "gclid", "ref", "source", "trk", "trackingid"}


def _contains(text: str, term: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(term.lower()) + r"(?!\w)", text) is not None


def score_job(job: dict, profile: dict) -> tuple[int, list[str], list[str]]:
    title = str(job.get("title") or "").lower()
    desc = str(job.get("description") or "").lower()
    text = f"{title} {desc}"
    reasons: list[str] = []
    flags: list[str] = []

    profile_skills = {str(s).strip().lower() for group in profile.get("skills", {}).values() for s in group if str(s).strip()}
    matched = sorted(skill for skill in profile_skills if _contains(text, skill))
    # Cap at the five strongest explicit skill matches; broad tokens like "IT" do not count.
    tech = min(25, len(matched) * 5)
    reasons.append(f"Tecnologías explícitas: {', '.join(matched[:5]) or 'sin coincidencias'} ({tech}/25)")

    education_items = profile.get("education", [])
    education_terms = set()
    for item in education_items:
        degree = str(item.get("degree", "")).lower()
        if "sistemas" in degree or "system" in degree:
            education_terms.update(("systems analyst", "analista de sistemas", "information systems", "sistemas"))
        if "business" in degree.lower() or "negocio" in degree:
            education_terms.update(("business", "negocio"))
    edu_hit = any(_contains(text, term) for term in education_terms)
    education = 15 if edu_hit else 0
    if any(_contains(text, term) for term in ("functional analysis", "análisis funcional", "analisis funcional", "requirements", "requerimientos")):
        education += 5
    reasons.append(f"Formación y análisis: {education}/20")

    seniority = 15 if any(_contains(title, t) for t in LEVEL_JUNIOR) else 8 if not any(_contains(text, t) for t in LEVEL_SENIOR) else 0
    reasons.append(f"Seniority: {seniority}/15")

    target_roles = [str(x).lower() for x in profile.get("target_roles", [])]
    role_match = next((r for r in target_roles if _contains(title, r)), None)
    if not role_match:
        role_match = next((key for key, variants in ROLE_SYNONYMS.items() if any(_contains(title, v) for v in variants)), None)
    role = 15 if role_match else 0
    reasons.append(f"Rol: {role_match or 'sin coincidencia clara'} ({role}/15)")

    required_raw = job.get("required", [])
    required_text = required_raw if isinstance(required_raw, str) else " ".join(str(x) for x in required_raw)
    preferred_raw = job.get("preferred", [])
    preferred_text = preferred_raw if isinstance(preferred_raw, str) else " ".join(str(x) for x in preferred_raw)
    # Unmentioned English is neutral; explicit requirements are matched only against verified profile data.
    english_level = str(profile.get("english", {}).get("level", "")).upper()
    english_mentions = any(x in text for x in ("english", "inglés", "ingles", "idioma inglés", "english level"))
    english_req = re.search(r"\b(C2|C1|B2|B1|A2|A1)\b", required_text + " " + text.upper())
    english = 10 if english_mentions and english_level and (not english_req or english_req.group(1) in {"A1", "A2", "B1", "B2"}) else 0 if english_mentions else 5
    reasons.append(f"Inglés: {'sin mención (neutral)' if not english_mentions else english_level or 'sin nivel verificado'} ({english}/10)")

    location_value = " ".join(str(x) for x in (job.get("location"), job.get("modality"))).lower()
    target_locations = [str(x).lower() for x in profile.get("locations", [])]
    loc = 10 if any(x in location_value for x in target_locations) or any(x in location_value for x in ("remote", "remoto", "híbrido", "hibrido")) else 0
    reasons.append(f"Ubicación/modalidad: {loc}/10")

    schedule_value = " ".join((str(job.get("employment_type") or ""), desc)).lower()
    prefs = profile.get("preferences", {})
    schedule = 5 if any(x in schedule_value for x in ("part-time", "part time", "medio tiempo", "jornada parcial")) and prefs.get("part_time") else 5 if any(x in schedule_value for x in ("full-time", "full time", "tiempo completo", "jornada completa")) else 0
    reasons.append(f"Jornada: {schedule}/5")

    score = tech + education + seniority + role + english + loc + schedule
    hard_mismatch = []
    exp_pattern = re.compile(r"(\d+)\+?\s*(?:years(?: of experience)?|años(?: de experiencia)?)", re.I)
    markers = ("required", "must have", "minimum", "at least", "requerido", "obligatorio", "excluyente", "indispensable", "mínimo", "minimo", "al menos")
    pref_markers = ("preferred", "desirable", "nice to have", "a plus", "deseable", "valorado", "valorada")
    exp_sentences = [s for s in re.split(r"(?<=[.!?;\n])", desc + "\n" + preferred_text.lower()) if exp_pattern.search(s)]
    mandatory_years = exp_pattern.search(required_text.lower())
    if mandatory_years and int(mandatory_years.group(1)) >= 3:
        hard_mismatch.append(f"Exige {mandatory_years.group(1)} años de experiencia")
    else:
        for sentence in exp_sentences:
            years = exp_pattern.search(sentence)
            is_preferred = any(marker in sentence.lower() for marker in pref_markers)
            is_mandatory = years.group(0).find("+") >= 0 or any(marker in sentence.lower() for marker in markers)
            if is_mandatory and not is_preferred and int(years.group(1)) >= 3:
                hard_mismatch.append(f"Exige {years.group(1)} años de experiencia")
                break
    english_high_required = any(_contains(required_text.lower(), x) for x in ("c1", "c2", "native english", "inglés nativo"))
    if not english_high_required:
        english_high_required = any(any(marker in sentence for marker in markers) and any(x in sentence for x in ("c1", "c2", "native english", "inglés nativo")) for sentence in re.split(r"(?<=[.!?;\n])", desc.lower()))
    if english_high_required and english_level not in {"C1", "C2"}:
        hard_mismatch.append("Inglés requerido por encima del nivel configurado")
    if hard_mismatch:
        score = min(score, 49)
        flags.extend(hard_mismatch)
    if not job.get("company"):
        flags.append("Empresa no identificada")
    return min(100, score), reasons, flags


def normalize_key(job: dict) -> str:
    url = str(job.get("url") or "").strip()
    if url:
        p = urlsplit(url)
        host = (p.hostname or "").lower().removeprefix("www.")
        path = re.sub(r"/+", "/", p.path).rstrip("/").lower()
        query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_")]
        return urlunsplit((p.scheme.lower(), host, path, urlencode(sorted(query)), ""))
    parts = [unicodedata.normalize("NFKD", str(job.get(k) or "")).encode("ascii", "ignore").decode().lower() for k in ("title", "company", "location")]
    return re.sub(r"[^a-z0-9]+", " ", " ".join(parts)).strip()
