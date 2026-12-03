"""Local multi-project registry with read-only audit checkout support."""
import argparse, datetime, html, json, re, secrets, sys, webbrowser
from pathlib import Path
from inspector import run, detect, inside
from github_projects import repository_name, snapshot
from preferences import for_audit
from scenarios import authorized as scenarios_authorized

def load(home):
    p=home/"projects.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

def save(home,projects):
    home.mkdir(parents=True,exist_ok=True)
    p=home/"projects.json"; tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(projects,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(p)

def valid_id(id):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}",id): raise ValueError("Invalid project id")
    return id

def add(home,id,root,url=None,github=None):
    valid_id(id); root=root.resolve()
    if not root.is_dir(): raise ValueError("Project checkout not found")
    projects=load(home)
    if id in projects: raise ValueError("Project already registered")
    projects[id]={"path":str(root),"url":url,"platform":detect(root)}
    if github: projects[id]["github"] = github
    save(home,projects);return projects[id]

def connect_github(home, id, repository, branch=None, url=None):
    valid_id(id)
    repository = repository_name(repository)
    if id in load(home):
        raise ValueError("Project already registered")
    checkout = snapshot(home, id, repository, branch)
    return add(home, id, checkout, url, {"repository": repository, "branch": branch})


def audit(home,id,*,allow_scenarios=False):
    valid_id(id); p=load(home)[id]; root=Path(p["path"]).resolve()
    if allow_scenarios and not scenarios_authorized(p.get("url"),None,True):
        raise ValueError("Scenarios require an unauthenticated local test environment")
    if not root.is_dir(): raise ValueError("Project checkout no longer exists")
    if p.get("github"):
        connection = p["github"]
        root = snapshot(home, id, connection["repository"], connection["branch"])
    c=inside(root,"ui-inspector.json"); cfg=json.loads(c.read_text(encoding="utf-8")) if c.is_file() else {}
    contract = cfg.get("design_checks", [])
    cfg = {**cfg, "name": id, "design_checks": [*contract, *for_audit(home, id, contract)]}
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+secrets.token_hex(4)
    out=home/"reports"/id/stamp
    doc=run(root,cfg,p["url"],out,allow_scenarios=allow_scenarios)
    return doc,out

def dashboard(home):
    projects=load(home); home.mkdir(parents=True,exist_ok=True)
    esc=lambda v:html.escape(str(v),quote=True)
    cards=[]
    for id,p in sorted(projects.items()):
        valid_id(id)
        runs=[]
        for f in sorted((home/"reports"/id).glob("*/report.json"),reverse=True):
            if not re.fullmatch(r"\d{8}T\d{6}Z-[0-9a-f]{8}",f.parent.name):continue
            try:d=json.loads(f.read_text(encoding="utf-8"))
            except (OSError,ValueError):continue
            counts={s:sum(r["status"]==s for r in d["checks"]) for s in ("PASS","FAIL","REVIEW","NOT TESTED","N/A")}
            link=f"reports/{id}/{f.parent.name}/index.html"
            runs.append(f'<tr><td><a href="{link}">{esc(d["timestamp"])}</a></td><td>{esc(d["verdict"])}</td><td>{esc(d.get("commit", "unknown")[:12])}</td><td>{counts["PASS"]}</td><td>{counts["FAIL"]}</td><td>{counts["REVIEW"]}</td><td>{counts["NOT TESTED"]}</td><td>{counts["N/A"]}</td></tr>')
        table='<table><thead><tr><th>Run</th><th>Verdict</th><th>Commit</th><th>Pass</th><th>Fail</th><th>Review</th><th>Untested</th><th>N/A</th></tr></thead><tbody>'+"".join(runs)+'</tbody></table>' if runs else '<p class="muted">No audit yet</p>'
        cards.append(f'<section><h2>{esc(id)}</h2><p class="muted">{esc(p["platform"])} · {len(runs)} audits</p><div class="scroll" tabindex="0" role="region" aria-label="Audits for {esc(id)}">{table}</div></section>')
    out=home/"index.html"
    out.write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>UI Inspector | History</title><style>:root{color-scheme:light dark}*{box-sizing:border-box}body{font:15px/1.5 system-ui;margin:0}main{max-width:1100px;margin:auto;padding:24px}h1{font-size:28px;margin:0}h2{font-size:19px;margin:0}section{border:1px solid #8885;border-radius:10px;padding:20px;margin-top:16px}.muted{opacity:.7}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;white-space:nowrap}td,th{padding:10px;text-align:left;border-bottom:1px solid #8884}a{color:inherit;text-underline-offset:3px}</style><main><h1>Audit history</h1><p><a href="/">Projects</a></p>'''+("".join(cards) or '<p>No projects registered. Use projects.py add.</p>')+"</main></html>",encoding="utf-8")
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument("--home",type=Path,default=Path.home()/".ui-inspector");sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("add");a.add_argument("id");a.add_argument("path",type=Path);a.add_argument("--url")
    a=sub.add_parser("connect-github");a.add_argument("id");a.add_argument("repository");a.add_argument("--branch");a.add_argument("--url")
    a=sub.add_parser("audit");a.add_argument("id");a.add_argument("--gate",action="store_true");a.add_argument("--scenarios",action="store_true")
    sub.add_parser("list")
    a=sub.add_parser("dashboard");a.add_argument("--open",action="store_true")
    a=p.parse_args();home=a.home.resolve()
    if a.cmd=="add": print(json.dumps(add(home,a.id,a.path,a.url),ensure_ascii=False))
    elif a.cmd=="connect-github": print(json.dumps(connect_github(home,a.id,a.repository,a.branch,a.url)))
    elif a.cmd=="list": print(json.dumps(load(home),ensure_ascii=False,indent=2))
    elif a.cmd=="audit":
        doc,out=audit(home,a.id,allow_scenarios=a.scenarios);dashboard(home);print(doc["verdict"]);print(out/"index.html")
        return int(a.gate and doc["verdict"] in ("BLOCK","INCOMPLETE"))
    else:
        f=dashboard(home);print(f)
        if a.open:webbrowser.open(f.as_uri())
    return 0
if __name__=="__main__":sys.exit(main())
