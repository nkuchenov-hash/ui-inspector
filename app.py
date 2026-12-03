"""Loopback-only control panel for trusted local project checkouts."""
import argparse, html, json, secrets, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlencode
from projects import load,add,audit,dashboard,valid_id,connect_github
from scenarios import authorized as scenarios_authorized
from panel_views import shell, rules_view, skills_view
from audit_views import recorded_runs, audits_view, violations_view, design_view, lab_view
from review_storage import provider_config, report_directory, store_review
from ai_review import checked_picture

def create_server(home,port=8765):
    home=home.resolve(); home.mkdir(parents=True,exist_ok=True)
    token=secrets.token_urlsafe(32); jobs={}; lock=threading.Lock()
    reviewer=provider_config(); review_states={}
    esc=lambda s:html.escape(str(s),quote=True)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def respond(self,body,status=200,kind="text/html; charset=utf-8"):
            if isinstance(body,str):body=body.encode()
            self.send_response(status);self.send_header("Content-Type",kind);self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer");self.send_header("X-Frame-Options","DENY");self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def allowed_host(self):
            return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}"
        def redirect(self,path):
            self.send_response(303);self.send_header("Location",path);self.send_header("Cache-Control","no-store");self.end_headers()
        def do_GET(self):
            if not self.allowed_host():return self.respond("Invalid host",403)
            u=urlsplit(self.path);q=parse_qs(u.query)
            if u.path=="/healthz":return self.respond('{"status":"ok"}',kind="application/json")
            if u.path=="/start" and secrets.compare_digest(q.get("token",[""])[0],token):
                self.send_response(303);self.send_header("Set-Cookie",f"inspector={token}; HttpOnly; SameSite=Strict; Path=/");self.send_header("Referrer-Policy","no-referrer");self.send_header("Location","/");self.end_headers();return
            if not self.auth():return self.respond("Open the one-time launch link from the terminal.",403)
            if u.path=="/":
                with lock: snapshot=dict(jobs)
                rows=[]
                registered = load(home)
                for id,p in sorted(registered.items()):
                    state=snapshot.get(id,{"status":"Idle"})
                    local = scenarios_authorized(p.get("url"),None,True)
                    extra = (f'<button name="scenarios" value="1">Run local scenarios</button>'
                             '<p>Use scenarios only on a disposable local test environment. Network is blocked during interactions.</p>') if local else ""
                    rows.append(f'<section><h2>{esc(id)}</h2><p>{esc(p["platform"])} · {esc(state["status"])}</p><form method="post" action="/audit"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="id" value="{esc(id)}"><button>Run audit</button> {extra}</form></section>')
                for id, state in snapshot.items():
                    if id not in registered:
                        rows.append(f'<p role="status">{esc(id)} · {esc(state["status"])}</p>')
                forms = f'''<section><h2>Connect GitHub repository</h2><form action="/github" method="post">
<input type="hidden" name="csrf" value="{token}"><label>Project ID<input name="id" required></label>
<label>Repository URL or owner/name<input name="repository" required></label>
<label>Branch (optional)<input name="branch"></label><label>Authorized preview URL (optional)<input name="url" type="url"></label>
<button>Connect repository</button></form></section>
<section><h2>Connect local checkout</h2><form action="/add" method="post">
<input type="hidden" name="csrf" value="{token}"><label>Project ID<input name="id" required></label>
<label>Local checkout path<input name="path" required></label>
<label>Authorized preview URL (optional)<input name="url" type="url"></label>
<button>Add project</button></form></section>'''
                return self.respond(shell("Projects", ("".join(rows) or "<p>No projects registered.</p>") + forms))
            if u.path == "/rules":
                return self.respond(rules_view())
            if u.path == "/skills":
                return self.respond(skills_view())
            if u.path in ("/audits", "/releases", "/violations", "/design-systems", "/lab"):
                runs = recorded_runs(home, load(home))
                if u.path == "/violations":
                    return self.respond(violations_view(runs, q))
                if u.path == "/design-systems":
                    return self.respond(design_view(runs))
                if u.path == "/lab":
                    with lock: states=dict(review_states)
                    return self.respond(lab_view(home, runs, q, reviewer=reviewer, csrf=token, review_states=states))
                return self.respond(audits_view(runs, releases=u.path == "/releases"))
            if u.path == "/settings":
                return self.respond(shell("Settings",
                    f"<dl><dt>Data directory</dt><dd><code>{esc(home)}</code></dd>"
                    "<dt>Authentication</dt><dd>Local browser session</dd>"
                    "<dt>Runtime</dt><dd>Chromium browser checks</dd></dl>"))
            if u.path=="/history":
                return self.respond(dashboard(home).read_text(encoding="utf-8"))
            if u.path.startswith("/reports/"):
                try:
                    rel=u.path.lstrip("/")
                    target=(home/rel).resolve()
                    if not target.is_relative_to(home/"reports") or target.suffix not in (".html",".json",".png") or not target.is_file():raise ValueError()
                    kind={".html":"text/html; charset=utf-8",".json":"application/json",".png":"image/png"}[target.suffix]
                    return self.respond(target.read_bytes(),kind=kind)
                except (OSError,ValueError):return self.respond("Not found",404)
            return self.respond("Not found",404)
        def auth(self):
            return any(secrets.compare_digest(v.strip(),"inspector="+token) for v in self.headers.get("Cookie","").split(";"))
        def do_POST(self):
            if not self.allowed_host() or not self.auth() or self.headers.get("Origin")!=f"http://127.0.0.1:{self.server.server_port}":return self.respond("Forbidden",403)
            if not self.headers.get("Content-Type","").startswith("application/x-www-form-urlencoded"):return self.respond("Invalid form",400)
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=16384:raise ValueError("Invalid request length")
                fields=parse_qs(self.rfile.read(n).decode(),keep_blank_values=True);get=lambda k:fields.get(k,[""])[0]
                if not secrets.compare_digest(get("csrf"),token):return self.respond("Forbidden",403)
                id=valid_id(get("id"))
                if self.path=="/add":
                    with lock:
                        if any(job["status"] == "Connecting" for job in jobs.values()):
                            raise ValueError("A GitHub connection is in progress")
                        add(home,id,Path(get("path")),get("url") or None)
                elif self.path=="/github":
                    with lock:
                        if id in load(home) or any(job["status"] == "Connecting" for job in jobs.values()):
                            raise ValueError("Project already registered or connecting")
                        jobs[id] = {"status": "Connecting"}
                    def connect():
                        try:
                            connect_github(home, id, get("repository"), get("branch") or None, get("url") or None)
                            status = "Connected"
                        except Exception as error:
                            status = f"Connection error: {error}"
                        with lock:
                            jobs[id] = {"status": status}
                    threading.Thread(target=connect, daemon=True).start()
                elif self.path=="/review":
                    if not reviewer:raise ValueError("Local AI provider is not configured")
                    run_id=get("run");capture=get("capture");context=get("context")
                    if len(context)>2000:raise ValueError("Context too long")
                    if id not in load(home):raise ValueError("Unknown project")
                    directory=report_directory(home,id,run_id)
                    checked_picture(directory,capture)
                    key=(id,run_id,capture)
                    with lock:
                        if any(v=="Running" for v in review_states.values()):raise ValueError("An AI review is already running")
                        review_states[key]="Running"
                    def run_review():
                        try:status=store_review(directory,capture,reviewer,context)["status"]
                        except Exception:status="NOT TESTED"
                        with lock:review_states[key]=status
                    threading.Thread(target=run_review,daemon=True).start()
                    return self.redirect("/lab?"+urlencode({"project":id,"run":run_id,"capture":capture}))
                elif self.path=="/audit":
                    with lock:
                        registered=load(home)
                        if id not in registered:raise ValueError("Unknown project")
                        scenarios=get("scenarios")=="1"
                        if scenarios and not scenarios_authorized(registered[id].get("url"),None,True):raise ValueError("Local test environment required")
                        if any(j["status"]=="Running" for j in jobs.values()):raise ValueError("An audit is already running")
                        jobs[id]={"status":"Running"}
                    def work():
                        try:d,_=audit(home,id,allow_scenarios=scenarios);status=d["verdict"]
                        except Exception as e:status="ERROR: "+str(e)
                        with lock:jobs[id]={"status":status}
                    threading.Thread(target=work,daemon=True).start()
                else:return self.respond("Not found",404)
                return self.redirect("/")
            except (ValueError,OSError,KeyError) as e:return self.respond(esc(e),400)
    srv=ThreadingHTTPServer(("127.0.0.1",port),Handler)
    return srv,token

def main():
    p=argparse.ArgumentParser();p.add_argument("--home",type=Path,default=Path.home()/".ui-inspector");p.add_argument("--port",type=int,default=8765);p.add_argument("--no-open",action="store_true");a=p.parse_args()
    srv,token=create_server(a.home,a.port);url=f"http://127.0.0.1:{srv.server_port}/start?token={token}"
    print(url,flush=True)
    if not a.no_open:webbrowser.open(url)
    try:srv.serve_forever()
    except KeyboardInterrupt:pass
    finally:srv.server_close()
if __name__=="__main__":main()
