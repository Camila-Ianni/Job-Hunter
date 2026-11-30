"""Local HTTP dashboard and API. Application sends no job applications."""
from __future__ import annotations

import json
import logging
import os
import re
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from job_hunter.sources import _adzuna_config, _jooble_config, is_configured, search_all
from job_hunter.store import STATUSES, Store

ROOT = Path(__file__).parent.resolve()


def load_env_file(path=ROOT / ".env"):
    """Load simple KEY=VALUE lines without printing secret values."""
    if not Path(path).is_file():
        return
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
            os.environ.setdefault(name, value.strip().strip("\"'"))


load_env_file()
PROFILE = json.loads((ROOT / "profile/candidate.json").read_text(encoding="utf-8"))
STORE = Store(ROOT / "data/job_hunter.db", PROFILE)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%Y-%m-%dT%H:%M:%S%z")
LOG = logging.getLogger("job_hunter")

PAGE = r'''<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Job Hunter</title><style>
*{box-sizing:border-box}body{margin:0;background:#0b1220;color:#e7edf7;font:15px system-ui}header{padding:24px 5vw;background:#111c2e;border-bottom:1px solid #27364b;display:flex;justify-content:space-between;align-items:center}h1{margin:0;font-size:24px}.wrap{max-width:1200px;margin:28px auto;padding:0 22px}.stats{display:flex;gap:12px;flex-wrap:wrap}.stat,.card{background:#121e30;border:1px solid #27364b;border-radius:12px;padding:16px}.stat{min-width:140px;flex:1}.num{font-size:27px;font-weight:700}.toolbar{display:flex;gap:10px;margin:22px 0;flex-wrap:wrap}button,select,input{font:inherit;color:inherit;background:#1a2a41;border:1px solid #344965;border-radius:8px;padding:10px 13px}button{cursor:pointer;background:#2563eb;border:0;font-weight:600}button:disabled{opacity:.55;cursor:wait}.secondary{background:#1a2a41}#jobs{display:grid;gap:13px}.card h2{margin:0 0 7px;font-size:19px}.muted{color:#9cabc0}.score{float:right;color:#67e8b2;font-size:20px;font-weight:700}.pill{display:inline-block;padding:4px 9px;background:#20334e;border-radius:99px;margin:7px 5px 0 0;font-size:12px}.pill.error{background:#512a35;color:#ffc4c4}.pill.ok{color:#8ef0ba}a{color:#8dbaff}.description{line-height:1.45;color:#ced7e5}.actions{display:flex;gap:8px;margin-top:12px;align-items:center}.empty{padding:40px;text-align:center;color:#a9b5c7}.notice{margin:12px 0;padding:12px;border-radius:9px;background:#172943;white-space:pre-wrap}.notice.error{background:#472733;color:#ffd1d7}.sources{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0 15px}@media(max-width:600px){header{align-items:flex-start;gap:10px;flex-direction:column}}
</style></head><body><header><h1>🎯 Job Hunter</h1><span class="muted">Búsqueda local · Envíos desactivados</span></header><main class="wrap"><section id="stats" class="stats"></section><p id="sourceStatus" class="sources"></p><div class="toolbar"><button id="searchButton" onclick="searchJobs()">Buscar ofertas ahora</button><select id="filter" onchange="load()"><option value="">Todos los estados</option><option value="new">Nuevas</option><option value="saved">Guardadas</option><option value="review">Revisar</option><option value="applied">Postuladas</option><option value="discarded">Descartadas</option></select><select id="min" onchange="load()"><option value="0">Cualquier match</option><option value="60">60+</option><option value="70">70+</option><option value="80">80+</option><option value="90">90+</option></select><button class="secondary" onclick="load('recent')">Más recientes</button><button class="secondary" onclick="addManual()">Agregar oferta manual</button></div><p id="message" class="notice" hidden></p><section id="jobs"></section></main><script>
const timeoutMs=30000;let lastOrder='score';
async function api(path,options={}){const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeoutMs);try{const r=await fetch(path,{...options,signal:controller.signal,headers:{...(options.body?{'Content-Type':'application/json'}:{}),...(options.headers||{})}});let payload;try{payload=await r.json()}catch{throw new Error(`El servidor respondió con un formato inválido (HTTP ${r.status}).`)}if(!r.ok||payload.ok===false)throw new Error(payload.error?.message||`Error del servidor (HTTP ${r.status}).`);return payload.data}catch(e){if(e.name==='AbortError')throw new Error('La solicitud tardó demasiado. Revisá la conexión e intentá nuevamente.');if(e instanceof TypeError)throw new Error('No se pudo conectar con Job Hunter. Comprobá que el servidor siga activo.');throw e}finally{clearTimeout(timer)}}
function esc(x){return String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}function showMessage(text,error=false){const m=document.querySelector('#message');m.hidden=!text;m.className='notice'+(error?' error':'');m.textContent=text}
async function load(order){if(order)lastOrder=order;try{const [stats,status]=await Promise.all([api('/api/stats'),api('/api/status')]);document.querySelector('#stats').innerHTML=[['total','Ofertas'],['new','Nuevas'],['saved','Guardadas'],['review','A revisar'],['applied','Postuladas']].map(([k,label])=>`<div class="stat"><div class="muted">${label}</div><div class="num">${stats[k]||0}</div></div>`).join('');const states=Object.entries(status.sources||{}).map(([name,s])=>`<span class="pill ${s.status==='ok'?'ok':s.status==='missing_credentials'?'':'error'}">${esc(name)}: ${esc(s.message||s.status)}</span>`);states.push(`<span class="pill">Última búsqueda: ${esc(status.last_search||'nunca')}</span>`);document.querySelector('#sourceStatus').innerHTML=states.join('');const q=new URLSearchParams({status:document.querySelector('#filter').value,min:document.querySelector('#min').value,order:lastOrder});const jobs=await api('/api/jobs?'+q);document.querySelector('#jobs').innerHTML=jobs.map(j=>`<article class="card"><span class="score">${j.score}/100</span><h2>${esc(j.title||'Sin título')}</h2><div>${esc(j.company||'Empresa no indicada')} · ${esc(j.location||'Ubicación no indicada')} · ${esc(j.source||'Manual')}</div>${(j.flags||[]).length?`<p>${j.flags.map(x=>`<span class="pill error">⚠ ${esc(x)}</span>`).join('')}</p>`:''}<p class="description">${esc((j.description||'').slice(0,420))}</p><div>${(j.reasons||[]).map(x=>`<span class="pill">${esc(x)}</span>`).join('')}</div><div class="actions">${safeHref(j.url)?`<a target="_blank" rel="noopener noreferrer" href="${esc(j.url)}">Abrir oferta ↗</a>`:''}<select aria-label="Estado de oferta" onchange="changeStatus(${j.id},this.value)">${['new','saved','review','applied','discarded'].map(x=>`<option value="${x}" ${x===j.status?'selected':''}>${x}</option>`).join('')}</select></div></article>`).join('')||'<div class="empty">Todavía no hay ofertas. Ejecutá una búsqueda o agregá una oferta manual.</div>'}catch(e){showMessage(e.message,true)}}
function safeHref(value){try{return ['http:','https:'].includes(new URL(value,location.href).protocol)&&/^https?:\/\//i.test(value)}catch{return false}}
async function changeStatus(id,value){try{await api('/api/jobs/'+id,{method:'POST',body:JSON.stringify({status:value})});showMessage('Estado actualizado.');await load()}catch(e){showMessage(e.message,true)}}
async function searchJobs(){const button=document.querySelector('#searchButton');button.disabled=true;button.textContent='Buscando…';showMessage('Búsqueda en curso. Una fuente caída no bloquea a las demás.');try{const result=await api('/api/search',{method:'POST',body:'{}'});const detail=Object.entries(result.sources||{}).map(([n,s])=>`${n}: ${s.message||s.found+' ofertas'}`).join('\n');showMessage(`${result.added} ofertas nuevas guardadas (${result.found} recibidas).\n${detail||'No hay fuentes habilitadas. Configurá las claves API en .env.'}`);await load()}catch(e){showMessage(e.message,true)}finally{button.disabled=false;button.textContent='Buscar ofertas ahora'}}
async function addManual(){const title=prompt('Título del puesto');if(!title)return;const job={title,company:prompt('Empresa')||'',location:prompt('Ubicación')||'',url:prompt('URL de la oferta')||'',description:prompt('Descripción y requisitos')||''};try{await api('/api/jobs',{method:'POST',body:JSON.stringify(job)});showMessage('Oferta guardada.');await load()}catch(e){showMessage(e.message,true)}}
load();
</script></body></html>'''


def _ok(data, message=None):
    payload = {"ok": True, "data": data}
    if message:
        payload["message"] = message
    return payload


def _safe_external_url(value):
    if value in (None, ""):
        return True
    try:
        p = urlsplit(value)
        return p.scheme in {"https", "http"} and bool(p.hostname) and not any(c in value for c in "\r\n\t")
    except (TypeError, ValueError):
        return False


def make_server(host="127.0.0.1", port=8765, store=None, profile=None, searcher=None, bind=True):
    db = store or STORE
    candidate = profile or PROFILE
    run_search = searcher or search_all

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def respond(self, payload, status=200, content_type="application/json; charset=utf-8"):
            self._response_status = status
            body = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
            self.close_connection = True

        def error(self, status, code, message, details=None):
            error = {"code": code, "message": message}
            if details is not None:
                error["details"] = details
            self.respond({"ok": False, "error": error}, status)

        def body_json(self):
            raw_length = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_length)
            except (TypeError, ValueError):
                raise ValueError("Content-Length inválido.")
            if length < 0 or length > 1_000_000:
                raise ValueError("El cuerpo debe tener menos de 1 MB.")
            try:
                value = json.loads(self.rfile.read(length) or b"{}")
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise ValueError("El cuerpo debe contener JSON válido.")
            if not isinstance(value, dict):
                raise ValueError("El JSON debe ser un objeto.")
            return value

        def log_message(self, fmt, *args):
            # Exclude query strings to avoid logging user supplied data.
            code = getattr(self, "_response_status", "request")
            LOG.info("%s %s %s", self.client_address[0], urlsplit(self.path).path, code)

        def do_GET(self):
            try:
                parsed = urlsplit(self.path)
                if parsed.path == "/":
                    self.respond(PAGE.encode("utf-8"), content_type="text/html; charset=utf-8")
                elif parsed.path == "/api/jobs":
                    q = parse_qs(parsed.query, strict_parsing=False)
                    status_filter = q.get("status", [""])[0]
                    if status_filter and status_filter not in STATUSES:
                        return self.error(400, "invalid_status", "El filtro de estado no es válido.")
                    min_value = q.get("min", ["0"])[0]
                    try:
                        minimum = int(min_value)
                    except (TypeError, ValueError):
                        return self.error(400, "invalid_minimum", "El puntaje mínimo debe ser un número entero entre 0 y 100.")
                    if not 0 <= minimum <= 100:
                        return self.error(400, "invalid_minimum", "El puntaje mínimo debe estar entre 0 y 100.")
                    order = q.get("order", ["score"])[0]
                    if order not in {"score", "recent"}:
                        return self.error(400, "invalid_order", "El orden debe ser 'score' o 'recent'.")
                    self.respond(_ok(db.list_jobs(status_filter, minimum, order)))
                elif parsed.path == "/api/stats":
                    self.respond(_ok(db.stats()))
                elif parsed.path == "/api/status":
                    last = db.get_meta("last_search")
                    source_state = {}
                    try:
                        previous = json.loads(db.get_meta("source_status") or "{}")
                    except (TypeError, json.JSONDecodeError):
                        previous = {}
                    for name, envs, checker in (("Adzuna", ("ADZUNA_APP_ID", "ADZUNA_APP_KEY"), _adzuna_config), ("Jooble", ("JOOBLE_API_KEY",), _jooble_config)):
                        _, config_error = checker()
                        missing = [x for x in envs if not is_configured(os.getenv(x))]
                        source_state[name] = previous.get(name, {})
                        current_status = "configuration_error" if config_error and not missing and not config_error.startswith("Falta") else "missing_credentials" if missing else source_state[name].get("status", "ready")
                        current_message = config_error if config_error else source_state[name].get("message", "Credenciales configuradas")
                        source_state[name].update({"configured": not bool(missing) and not bool(config_error), "status": current_status, "message": current_message})
                    self.respond(_ok({"sources": source_state, "last_search": last}))
                else:
                    self.error(404, "not_found", "La ruta solicitada no existe.")
            except (BrokenPipeError, ConnectionResetError):
                LOG.info("Cliente desconectado durante GET %s", urlsplit(self.path).path)
            except Exception:
                LOG.exception("Error no controlado en GET %s", urlsplit(self.path).path)
                if not self.wfile.closed:
                    try: self.error(500, "internal_error", "Ocurrió un error interno. Revisá los logs del servidor.")
                    except (BrokenPipeError, ConnectionResetError): pass

        def do_POST(self):
            try:
                path = urlsplit(self.path).path
                if path == "/api/search":
                    if self.body_json():
                        return self.error(400, "invalid_search_body", "POST /api/search no acepta parámetros en el cuerpo.")
                    jobs, sources = run_search(candidate)
                    added = db.add_jobs(jobs)
                    last = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    db.set_meta("last_search", last)
                    db.set_meta("source_status", json.dumps(sources, ensure_ascii=False))
                    active = [x for x in sources.values() if x.get("status") != "missing_credentials"]
                    if active and all(x.get("status") in {"error", "configuration_error"} for x in active):
                        return self.error(502, "sources_unavailable", "No se pudo consultar ninguna fuente.", {"sources": sources, "last_search": last})
                    self.respond(_ok({"found": len(jobs), "added": added, "sources": sources, "last_search": last}))
                elif path == "/api/jobs":
                    payload = self.body_json()
                    title = payload.get("title")
                    if not isinstance(title, str) or not title.strip() or len(title) > 300:
                        return self.error(400, "invalid_title", "El título es obligatorio y debe tener como máximo 300 caracteres.")
                    for key, limit in (("company", 300), ("location", 500), ("description", 50000), ("url", 2048), ("employment_type", 100)):
                        value = payload.get(key, "")
                        if value is not None and (not isinstance(value, str) or len(value) > limit):
                            return self.error(400, "invalid_field", f"El campo {key} tiene un formato o longitud no válido.")
                    if not _safe_external_url(payload.get("url", "")):
                        return self.error(400, "invalid_url", "La URL debe usar http o https y tener un dominio válido.")
                    payload["title"] = title.strip()
                    payload["source"] = "Manual"
                    added = db.add_jobs([payload])
                    self.respond(_ok({"added": added, "duplicate": not bool(added)}), 201 if added else 200)
                elif path.startswith("/api/jobs/"):
                    match = re.fullmatch(r"/api/jobs/(\d+)", path)
                    if not match:
                        return self.error(404, "not_found", "La ruta de oferta no existe.")
                    payload = self.body_json()
                    status = payload.get("status")
                    if status not in STATUSES:
                        return self.error(400, "invalid_status", "El estado debe ser new, saved, discarded, applied o review.")
                    if not db.update_status(int(match.group(1)), status):
                        return self.error(404, "job_not_found", "No se encontró la oferta indicada.")
                    self.respond(_ok({"id": int(match.group(1)), "status": status}))
                else:
                    self.error(404, "not_found", "La ruta solicitada no existe.")
            except ValueError as exc:
                self.error(400, "invalid_json", str(exc))
            except (BrokenPipeError, ConnectionResetError):
                LOG.info("Cliente desconectado durante POST %s", urlsplit(self.path).path)
            except Exception:
                LOG.exception("Error no controlado en POST %s", urlsplit(self.path).path)
                if not self.wfile.closed:
                    try: self.error(500, "internal_error", "Ocurrió un error interno. Revisá los logs del servidor.")
                    except (BrokenPipeError, ConnectionResetError): pass

        def do_HEAD(self):
            # Useful for health checks; no separate HEAD route contract is needed.
            if urlsplit(self.path).path in {"/", "/api/status", "/api/stats"}:
                self.respond(b"", 200)
            else:
                self.respond(b"", 404)

    if bind:
        server = ThreadingHTTPServer((host, port), Handler)
        server.daemon_threads = True
    else:
        # In-process API tests can exercise the exact request handler without opening sockets.
        server = type("HandlerHarness", (), {"RequestHandlerClass": Handler})()
    return server


def main():
    host = os.getenv("JOB_HUNTER_HOST", "127.0.0.1")
    port = int(os.getenv("JOB_HUNTER_PORT", "8765"))
    server = make_server(host, port)
    LOG.info("Job Hunter dashboard disponible en http://%s:%d", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOG.info("Cierre solicitado por usuario")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
