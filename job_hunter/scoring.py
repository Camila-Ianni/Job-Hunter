import re


def score_job(job: dict, profile: dict) -> tuple[int, list[str], list[str]]:
    text = " ".join(str(job.get(k, "")) for k in ("title", "description", "location", "employment_type")).lower()
    skills = [s for group in profile.get("skills", {}).values() for s in group]
    technology = min(25, round(25 * sum(1 for s in skills if s.lower() in text) / max(1, min(5, len(skills)))))
    education_terms = ["analyst", "analista", "systems", "sistemas", "requirements", "requerimientos", "sql", "functional", "funcional"]
    education = min(20, sum(2.5 for term in education_terms if term in text))
    junior_terms = ["junior", "jr", "trainee", "intern", "becario", "pasante", "entry level", "sin experiencia"]
    senior_terms = ["senior", "sr.", "lead", "principal", "5+ years", "5 years", "5 años", "3+ years", "3 años"]
    junior = 15 if any(t in text for t in junior_terms) else 7 if not any(t in text for t in senior_terms) else 0
    role = 15 if any(r.lower() in text for r in profile.get("target_roles", [])) else min(15, sum(5 for t in ["analyst", "analista", "qa", "tester", "developer", "desarrollador", "support", "soporte", "it"] if t in str(job.get("title", "")).lower()))
    english = 10 if ("b2" in text or "english" not in text and "inglés" not in text) else 7 if any(t in text for t in ["b1", "intermediate"]) else 0
    loc = str(job.get("location", "")).lower()
    location = 10 if any(x.lower() in loc for x in profile.get("locations", [])) or "remote" in text or "remoto" in text else 4
    schedule = 5 if any(x in text for x in ["part time", "part-time", "full time", "full-time", "jornada", "horario"]) else 3
    score = round(technology + education + junior + role + english + location + schedule)
    flags = []
    if any(t in text for t in senior_terms):
        score = min(score, 59)
        flags.append("Posible requisito de seniority/experiencia alto")
    if not job.get("company"):
        flags.append("Empresa no identificada")
    reasons = [f"Tecnologías {technology}/25", f"Formación/funcional {education}/20", f"Seniority {junior}/15", f"Rol {role}/15", f"Inglés {english}/10", f"Ubicación {location}/10", f"Horario {schedule}/5"]
    return min(100, score), reasons, flags


def normalize_key(job: dict) -> str:
    url = str(job.get("url", "")).split("?")[0].rstrip("/").lower()
    if url:
        return url
    return re.sub(r"\W+", " ", f"{job.get('title','')} {job.get('company','')} {job.get('location','')}".lower()).strip()
