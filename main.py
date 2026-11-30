import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from job_hunter.store import Store
from job_hunter.sources import search_all

ROOT = Path(__file__).parent
PROFILE = json.loads((ROOT / "profile/candidate.json").read_text())
STORE = Store(ROOT / "data/job_hunter.db", PROFILE)

PAGE = '''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Job Hunter</title><style>
*{box-sizing:border-box}body{margin:0;background:#0b1220;color:#e7edf7;font:15px system-ui}header{padding:24px 5vw;background:#111c2e;border-bottom:1px solid #27364b;display:flex;justify-content:space-between;align-items:center}h1{margin:0;font-size:24px}.wrap{max-width:1200px;margin:28px auto;padding:0 22px}.stats{display:flex;gap:12px;flex-wrap:wrap}.stat,.card{background:#121e30;border:1px solid #27364b;border-radius:12px;padding:16px}.stat{min-width:140px;flex:1}.num{font-size:27px;font-weight:700}.toolbar{display:flex;gap:10px;margin:22px 0;flex-wrap:wrap}button,select,input{font:inherit;color:inherit;background:#1a2a41;border:1px solid #344965;border-radius:8px;padding:10px 13px}button{cursor:pointer;background:#2563eb;border:0;font-weight:600}.secondary{background:#1a2a41}#jobs{display:grid;gap:13px}.card h2{margin:0 0 7px;font-size:19px}.muted{color:#9cabc0}.score{float:right;color:#67e8b2;font-size:20px;font-weight:700}.pill{display:inline-block;padding:4px 9px;background:#20334e;border-radius:99px;margin:7px 5px 0 0;font-size:12px}a{color:#8dbaff}.description{line-height:1.45;color:#ced7e5}.actions{display:flex;gap:8px;margin-top:12px}.empty{padding:40px;text-align:center;color:#a9b5c7}@media(max-width:600px){header{align-items:flex-start;gap:10px;flex-direction:column}}
</style><header><h1>🎯 Job Hunter</h1><span class="muted">Búsqueda local · Envíos desactivados</span></header><main class="wrap"><section id="stats" class="stats"></section><div class="toolbar"><button onclick="searchJobs()">Buscar ofertas ahora</button><select id="filter" onchange="load()"><option value="">Todos los estados</option><option value="new">Nuevas</option><option value="saved">Guardadas</option><option value="review">Revisar</option><option value="applied">Postuladas</option><option value="discarded">Descartadas</option></select><select id="min" onchange="load()"><option value="0">Cualquier match</option><option value="60">60+</option><option value="70">70+</option><option value="80">80+</option><option value="90">90+</option></select><button class="secondary" onclick="load('recent')">Más recientes</button><button class="secondary" onclick="addManual()">Agregar oferta manual</button></div><p id="message" class="muted"></p><section id="jobs"></section></main><script>
async function load(order='score'){let s=await fetch('/api/stats').then(r=>r.json());document.querySelector('#stats').innerHTML=['new','saved','review','applied'].map(k=>`<div class="stat"><div class="muted">${({new:'Nuevas',saved:'Guardadas',review:'A revisar',applied:'Postuladas'})[k]}</div><div class="num">${s[k]||0}</div></div>`).join('');let q=new URLSearchParams({status:document.querySelector('#filter').value,min:document.querySelector('#min').value,order});let jobs=await fetch('/api/jobs?'+q).then(r=>r.json());document.querySelector('#jobs').innerHTML=jobs.map(j=>`<article class="card"><span class="score">${j.score}/100</span><h2>${esc(j.title||'Sin título')}</h2><div>${esc(j.company||'Empresa no indicada')} · ${esc(j.location||'Ubicación no indicada')} · ${esc(j.source||'Manual')}</div><p>${(j.flags||[]).map(x=>`<span class="pill">⚠ ${esc(x)}</span>`).join('')}</p><p class="description">${esc((j.description||'').slice(0,420))}</p><div>${(j.reasons||[]).map(x=>`<span class="pill">${esc(x)}</span>`).join('')}</div><div class="actions">${j.url?`<a target="_blank" rel="noopener" href="${esc(j.url)}">Abrir oferta ↗</a>`:''}<select onchange="status(${j.id},this.value)"><option value="${j.status}">${j.status}</option>${['saved','review','applied','discarded','new'].filter(x=>x!==j.status).map(x=>`<option>${x}</option>`).join('')}</select></div></article>`).join('')||'<div class="empty">Todavía no hay ofertas. Ejecutá una búsqueda o agregá una oferta manual.</div>'}
function esc(x){return String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}async function status(id,value){await fetch('/api/jobs/'+id,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({status:value})});load()}async function searchJobs(){document.querySelector('#message').textContent='Buscando en las fuentes habilitadas…';let r=await fetch('/api/search',{method:'POST'}).then(r=>r.json());document.querySelector('#message').textContent=`Búsqueda terminada: ${r.added} ofertas nuevas.${r.errors.length?' Errores: '+r.errors.join(' | '):''}${!r.sources.length?' Configurá las claves API para activar fuentes.':''}`;load()}async function addManual(){let title=prompt('Título del puesto');if(!title)return;let job={title,company:prompt('Empresa')||'',location:prompt('Ubicación')||'',url:prompt('URL de la oferta')||'',description:prompt('Descripción y requisitos')||''};await fetch('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(job)});load()}load();
</script></html>'''


class Handler(BaseHTTPRequestHandler):
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def body_json(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = PAGE.encode(); self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        elif parsed.path == "/api/jobs":
            q = parse_qs(parsed.query); self.send_json(STORE.list_jobs(q.get("status", [""])[0], int(q.get("min", [0])[0]), q.get("order", ["score"])[0]))
        elif parsed.path == "/api/stats": self.send_json(STORE.stats())
        else: self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/search":
            jobs, errors = search_all(PROFILE); added = STORE.add_jobs(jobs)
            self.send_json({"found": len(jobs), "added": added, "errors": errors, "sources": [x for x, env in (("Adzuna", "ADZUNA_APP_ID"), ("Jooble", "JOOBLE_API_KEY")) if os.getenv(env) ]})
        elif parsed.path == "/api/jobs":
            job = self.body_json(); job["source"] = "Manual"; STORE.add_jobs([job]); self.send_json({"ok": True})
        elif parsed.path.startswith("/api/jobs/"):
            try: ok = STORE.update_status(int(parsed.path.rsplit("/", 1)[1]), self.body_json().get("status"))
            except ValueError: ok = False
            self.send_json({"ok": ok}, 200 if ok else 400)
        else: self.send_json({"error": "not found"}, 404)

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    host, port = os.getenv("JOB_HUNTER_HOST", "127.0.0.1"), int(os.getenv("JOB_HUNTER_PORT", "8765"))
    print(f"Job Hunter disponible en http://{host}:{port}")
    ThreadingHTTPServer((host, port), Handler).serve_forever()
