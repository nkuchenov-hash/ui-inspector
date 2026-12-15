"""Serve a public static site inside a GitHub runner without executing build scripts."""
import argparse
import json
import shutil
import tempfile
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from inspector import run,inside

SKIP={".git","node_modules","__pycache__",".venv","reports"}
LIMIT=100*1024*1024
# Download installers and archives are not required to render the web UI.
DOWNLOAD_SUFFIXES={".exe",".msi",".msix",".appx",".apk",".aab",".dmg",".pkg",".deb",".rpm",".zip",".7z",".tar",".gz",".iso"}

def copy_site(root,site,destination):
    root=root.resolve();site=inside(root,site)
    if not site.is_dir() or not (site/"index.html").is_file():raise ValueError("Select a static directory containing index.html")
    total=0;count=0
    destination.mkdir(parents=True,exist_ok=True)
    for path in site.rglob("*"):
        rel=path.relative_to(site)
        if any(part.startswith(".") or part in SKIP for part in rel.parts):continue
        if path.is_symlink():continue
        if not path.resolve().is_relative_to(site):raise ValueError("Static asset escapes site")
        if not path.is_file() or path.suffix.lower() in DOWNLOAD_SUFFIXES:continue
        count+=1;total+=path.stat().st_size
        if count>10000 or total>LIMIT:raise ValueError("Static site exceeds snapshot limit")
        target=destination/rel;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,target)
    if not (destination/"index.html").is_file():raise ValueError("No copied index.html")

class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    def list_directory(self,path):
        self.send_error(404);return None

def audit(root,site,out,allow_scenarios=False,with_lighthouse=False,storybook=False):
    root=root.resolve()
    config=inside(root,"ui-inspector.json")
    cfg=json.loads(config.read_text(encoding="utf-8")) if config.is_file() else {}
    cfg={**cfg,"platform":"web"}
    cfg.pop("_storybook",None)
    if storybook:
        from toolkit import storybook_routes
        cfg["routes"]=storybook_routes(inside(root,site))
        cfg["_storybook"]=True
    with tempfile.TemporaryDirectory() as temp:
        dest=Path(temp)/"site";copy_site(root,site,dest)
        with ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(dest))) as srv:
            worker=Thread(target=srv.serve_forever,daemon=True);worker.start()
            base=f"http://127.0.0.1:{srv.server_port}"
            def extra():
                if not with_lighthouse:return []
                from toolkit import lighthouse
                return lighthouse(base+"/",out,cfg.get("lighthouse_thresholds"))
            try:return run(root,cfg,base,out,read_only_network=True,allow_scenarios=allow_scenarios,extra_checks=extra)
            finally:srv.shutdown();worker.join()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("project",type=Path);p.add_argument("--site-directory",required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--gate",action="store_true");p.add_argument("--scenarios",action="store_true");p.add_argument("--lighthouse",action="store_true",help="Run Lighthouse on trusted static content");p.add_argument("--storybook",action="store_true",help="Audit built Storybook story previews");a=p.parse_args()
    doc=audit(a.project,a.site_directory,a.out,allow_scenarios=a.scenarios,with_lighthouse=a.lighthouse,storybook=a.storybook);print(doc["verdict"])
    raise SystemExit(int(a.gate and doc["verdict"] in ("BLOCK","INCOMPLETE")))
