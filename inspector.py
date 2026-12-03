"""UI Inspector: read-only repository and browser checks."""
import argparse, datetime, hashlib, html, json, os, re, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit

VERSION="0.4.0"
DEFAULTS={"web":["mobile-native","break-ui","emil-design-eng","review-animations","animation-performance"],"expo":["animate-expo","break-ui"],"native":[],"unknown":[]}

def item(id,status,message,evidence="",scope="repository",severity="required"):
    return dict(id=id,status=status,message=message,evidence=evidence,scope=scope,severity=severity)

def inside(root,path):
    p=(root/path).resolve()
    if not p.is_relative_to(root): raise ValueError("Path outside repository")
    return p

def read(root,path):
    p=inside(root,path)
    return p.read_text(encoding="utf-8",errors="replace") if p.is_file() else ""

def detect(root):
    try:
        p=json.loads(read(root,"package.json") or "{}")
        deps={**p.get("dependencies",{}),**p.get("devDependencies",{})}
    except (ValueError,TypeError): deps={}
    if "expo" in deps or "react-native" in deps: return "expo"
    if any(x in deps for x in ("react","next","vue","vite","svelte","@angular/core")) or (root/"index.html").is_file(): return "web"
    if any((root/x).exists() for x in ("pubspec.yaml","build.gradle","Package.swift","build.gradle.kts")): return "native"
    return "unknown"

def repository(root,cfg):
    platform=cfg.get("platform",detect(root)); rows=[]
    if platform not in DEFAULTS: raise ValueError("Unsupported profile")
    agent=read(root,"AGENTS.md")
    for f in ("AGENTS.md","DESIGN.md"):
        ok=bool(read(root,f).strip())
        rows.append(item("REPO."+f,"PASS" if ok else "FAIL",f+" present" if ok else f+" missing or empty",f))
    for s in cfg.get("required_skills",DEFAULTS[platform]):
        if not re.fullmatch(r"[a-zA-Z0-9_-]+",s): raise ValueError("Invalid skill name")
        path=f".agents/skills/{s}/SKILL.md"; txt=read(root,path)
        rows.append(item("SKILL."+s,"PASS" if txt.strip() else "FAIL","Skill present" if txt.strip() else "Skill missing",path))
        if txt.strip():
            digest=hashlib.sha256(inside(root,path).read_bytes()).hexdigest()
            expected=cfg.get("skill_hashes",{}).get(s)
            rows.append(item("HASH."+s,"NOT TESTED" if not expected else "PASS" if expected==digest else "FAIL","SHA-256 verification",digest,severity="required" if expected else "advisory"))
        rows.append(item("AGENT."+s,"PASS" if s in agent else "REVIEW","Skill name reference; not proof of usage","AGENTS.md",severity="advisory"))
    rows.append(item("AI.USAGE","NOT TESTED","Skill presence is not proof of usage.",severity="advisory"))
    if not cfg.get("design_checks"): rows.append(item("DESIGN.TOKENS","NOT TESTED","Project-specific checks required.",severity="advisory"))
    if platform=="unknown": rows.append(item("PROFILE","NOT TESTED","Explicit platform configuration required."))
    return platform,rows

JS=r"""() => {
const w=document.documentElement.clientWidth,h=document.documentElement.clientHeight;
const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&r.bottom>0&&r.top<h&&r.right>0&&r.left<w&&s.visibility!=='hidden'&&s.display!=='none'};
const desc=e=>({tag:e.tagName.toLowerCase(),id:e.id,label:(e.getAttribute('aria-label')||e.textContent||'').trim().slice(0,100),width:Math.round(e.getBoundingClientRect().width),height:Math.round(e.getBoundingClientRect().height)});
const controls=[...document.querySelectorAll('button,a[href],input,select,textarea,[role=button]')].filter(visible);
return {scrollWidth:document.documentElement.scrollWidth,controls:controls.length,small:controls.filter(e=>{const r=e.getBoundingClientRect();return r.width<44||r.height<44}).map(desc).slice(0,40),inputs:[...document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]),textarea,select')].filter(visible).filter(e=>parseFloat(getComputedStyle(e).fontSize)<16).map(desc).slice(0,40),viewport:document.querySelector('meta[name=viewport]')?.content||'',broken:[...document.images].filter(e=>e.complete&&!e.naturalWidth&&visible(e)).length};
}"""

def design_checks(page,cfg,scope,pic):
    rows=[]
    for i,rule in enumerate(cfg.get("design_checks",[])):
        name=rule.get("id",f"DSG-{i+1}")
        selector=rule["selector"]; prop=rule["property"]; expected=rule["expected"]
        loc=page.locator(selector); count=loc.count()
        if not count:
            rows.append(item(name,"NOT TESTED","No elements match design selector",selector,scope))
            continue
        values=loc.evaluate_all("(els, prop) => els.map(e=>getComputedStyle(e).getPropertyValue(prop).trim())",prop)
        allowed=expected if isinstance(expected,list) else [expected]
        bad=sorted(set(v for v in values if v not in allowed))
        rows.append(item(name,"FAIL" if bad else "PASS",f"{selector} / {prop}: {count} matched; unexpected values: {bad}",pic,scope))
    return rows

def accessibility_hints(page,scope,pic):
    data=page.evaluate("""() => ({
       title: document.title.trim(),
       language: document.documentElement.lang.trim(),
       unnamed: [...document.querySelectorAll('button,[role=button],a[href]')].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && !e.textContent.trim() && !e.getAttribute('aria-label') && !e.getAttribute('aria-labelledby') && !e.getAttribute('title') && !e.querySelector('img[alt],svg title')).map(e=>e.tagName+'#'+e.id).slice(0,40),
       missingAlt: [...document.images].filter(e=>e.getClientRects().length&&!e.hasAttribute('alt')).length
    })""")
    return [item("A11Y.TITLE","PASS" if data["title"] else "REVIEW","Document title present" if data["title"] else "Missing document title",pic,scope,"advisory"),
            item("A11Y.LANG","PASS" if data["language"] else "REVIEW","Document language declaration",pic,scope,"advisory"),
            item("A11Y.NAME","REVIEW" if data["unnamed"] else "PASS","Potential unnamed controls: "+str(data["unnamed"]),pic,scope,"advisory"),
            item("A11Y.ALT","REVIEW" if data["missingAlt"] else "PASS","Rendered images missing alt attribute: "+str(data["missingAlt"]),pic,scope,"advisory"),
            item("A11Y.FULL","NOT TESTED","Heuristics are not an accessibility conformance audit",scope=scope,severity="advisory")]

def browser(base,cfg,out,fixture=None):
    if not base and fixture is None: return [item("WEB.RUN","NOT TESTED","No running URL provided.")]
    if fixture is None and (urlsplit(base).scheme not in ("http","https") or not urlsplit(base).hostname or urlsplit(base).username): raise ValueError("HTTP(S) URL without credentials required")
    routes=cfg.get("routes",["/"]); widths=cfg.get("widths",[320,360,390,430,1280])
    if not isinstance(routes,list) or not routes or not isinstance(widths,list) or not widths:
        return [item("WEB.COVERAGE","NOT TESTED","Nonempty route and viewport inventories required.")]
    if any(type(w) is not int or not 240<=w<=3840 for w in widths): raise ValueError("Invalid viewport width")
    if len(set(widths))!=len(widths): raise ValueError("Duplicate viewport widths")
    from playwright.sync_api import sync_playwright
    rows=[]; out.mkdir(parents=True,exist_ok=True)
    if not any(w<600 for w in widths): rows.append(item("WEB.MOBILE","NOT TESTED","No mobile viewport configured."))
    with sync_playwright() as pw:
        opts={"headless":True}
        if os.getenv("UI_INSPECTOR_CHROMIUM"): opts["executable_path"]=os.environ["UI_INSPECTOR_CHROMIUM"]
        try: b=pw.chromium.launch(**opts)
        except Exception as e: return [item("WEB.RUN","NOT TESTED",str(e))]
        for ri,route in enumerate(routes):
            if not isinstance(route,str) or not route.startswith("/") or route.startswith("//") or "\\" in route: raise ValueError("Invalid route")
            for width in widths:
                mobile=width<600; scope=f"{route} @ {width}px"
                ctx=b.new_context(viewport={"width":width,"height":844 if mobile else 900},is_mobile=mobile,has_touch=mobile,device_scale_factor=1)
                page=ctx.new_page(); errors=[]; page.on("pageerror",lambda e: errors.append(str(e)))
                pic=f"screen-{ri}-{width}.png"
                try:
                    if fixture is not None: page.set_content(fixture,wait_until="load",timeout=20000); response=None
                    else: response=page.goto(base.rstrip("/")+route,wait_until="load",timeout=20000)
                    page.screenshot(path=str(out/pic),animations="disabled",timeout=10000)
                    d=page.evaluate(JS)
                    if fixture is None:
                        ok=response is not None and 200<=response.status<400
                        rows.append(item("WEB.HTTP","PASS" if ok else "FAIL",f"HTTP {response.status if response else 'unknown'}",pic,scope))
                        if not ok: continue
                    if cfg.get("_visual_dir"):
                        from visual import check
                        diff=f"diff-{ri}-{width}.png"
                        v=check(out/pic,Path(cfg["_visual_dir"]),scope,out/diff,cfg["name"],cfg.get("visual_channel_tolerance",16),cfg.get("visual_changed_limit",0.005))
                        rows.append(item("VIS-001",v["status"],v["reason"],pic+(" | "+diff if (out/diff).is_file() else ""),scope))
                    rows+=design_checks(page,cfg,scope,pic)
                    rows+=accessibility_hints(page,scope,pic)
                    overflow=d["scrollWidth"]-width
                    rows.append(item("MOB-002","FAIL" if overflow>1 else "PASS",f"Horizontal overflow: {overflow}px",pic,scope))
                    rows.append(item("WEB.JS","FAIL" if errors else "PASS",f"Uncaught JS errors: {len(errors)}",pic,scope))
                    rows.append(item("WEB.IMAGES","FAIL" if d["broken"] else "PASS",f"Broken visible images: {d['broken']}",pic,scope))
                    if mobile:
                        rows.append(item("WEB.VIEWPORT","PASS" if "width=device-width" in d["viewport"].replace(" ","").lower() else "FAIL","Viewport declaration",pic,scope))
                        rows.append(item("MOB-001","NOT TESTED" if not d["controls"] else "REVIEW" if d["small"] else "PASS",f"Controls below 44x44 CSS px: {len(d['small'])}",pic+" | "+json.dumps(d["small"],ensure_ascii=False),scope,"advisory"))
                        rows.append(item("WEB.INPUTS","REVIEW" if d["inputs"] else "PASS",f"Visible inputs below 16px: {len(d['inputs'])}",pic+" | "+json.dumps(d["inputs"],ensure_ascii=False),scope,"advisory"))
                except Exception as e: rows.append(item("WEB.SCREEN","NOT TESTED",str(e),scope=scope))
                finally: ctx.close()
        b.close()
    if not cfg.get("_visual_dir"): rows.append(item("VIS-001","NOT TESTED","No approved visual baseline configured.",severity="advisory"))
    for id,msg in [("WEB.DEVICE","Physical device not tested."),("WEB.GESTURES","Explicit interaction scenarios needed."),("WEB.MOTION","Motion quality not implemented.")]:
        rows.append(item(id,"NOT TESTED",msg,severity="advisory"))
    return rows

def report(out,doc):
    out.mkdir(parents=True,exist_ok=True)
    (out/"report.json").write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
    esc=lambda x:html.escape(str(x),quote=True)
    rows=[]
    for r in doc["checks"]:
        e=r["evidence"]; pic=e.split(" | ",1)[0]; evidence=esc(e)
        if re.fullmatch(r"screen-\d+-\d+\.png",pic) and (out/pic).is_file(): evidence=f'<a href="{pic}">Screenshot</a> '+esc(e[len(pic):])
        tail=e.split(" | ",1)[-1]
        if re.fullmatch(r"diff-\d+-\d+\.png",tail) and (out/tail).is_file(): evidence+=f' <a href="{tail}">Pixel diff</a>'
        rows.append("<tr>"+"".join("<td>"+esc(r[k])+"</td>" for k in ("status","id","scope","message"))+"<td>"+evidence+"</td></tr>")
    (out/"index.html").write_text('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>UI Inspector</title><style>body{font:15px system-ui;margin:2rem}table{border-collapse:collapse;width:100%}td,th{padding:.6rem;border-bottom:1px solid #ccc;text-align:left;overflow-wrap:anywhere}td:first-child{font-weight:bold}</style><h1>UI Inspector</h1><p>'+esc(doc["project"])+" · "+esc(doc["verdict"])+'</p><p>PASS only applies to the named check.</p><table><thead><tr><th>Status</th><th>Rule</th><th>Scope</th><th>Result</th><th>Evidence</th></tr></thead><tbody>'+"".join(rows)+"</tbody></table>",encoding="utf-8")

def run(root,cfg,base,out):
    cfg={**cfg,"name":cfg.get("name",root.name)}
    cfg.pop("_visual_dir",None)
    if cfg.get("visual_baseline"): cfg["_visual_dir"]=str(inside(root,cfg["visual_baseline"]))
    platform,rows=repository(root,cfg)
    if platform=="web":
        try: rows+=browser(base,cfg,out)
        except ImportError: rows.append(item("WEB.RUN","NOT TESTED","Install Playwright."))
    else: rows.append(item("RUNTIME","NOT TESTED","Runtime adapter unavailable."))
    try: commit=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError): commit="unknown"
    verdict="BLOCK" if any(r["severity"]=="required" and r["status"]=="FAIL" for r in rows) else "INCOMPLETE" if any(r["severity"]=="required" and r["status"]=="NOT TESTED" for r in rows) else "AUTOMATED CHECKS PASS — review pending"
    doc=dict(version=VERSION,project=cfg.get("name",root.name),platform=platform,commit=commit,timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),verdict=verdict,checks=rows)
    report(out,doc);return doc

def main():
    p=argparse.ArgumentParser();p.add_argument("repository",type=Path);p.add_argument("--url");p.add_argument("--out",type=Path,required=True);p.add_argument("--config",type=Path);p.add_argument("--gate",action="store_true");a=p.parse_args()
    root=a.repository.resolve()
    if not root.is_dir(): p.error("Repository not found")
    c=a.config or root/"ui-inspector.json";cfg=json.loads(c.read_text(encoding="utf-8")) if c.is_file() else {}
    doc=run(root,cfg,a.url,a.out.resolve());print(doc["verdict"]);print(a.out/"index.html")
    return int(a.gate and doc["verdict"] in ("BLOCK","INCOMPLETE"))
if __name__=="__main__": sys.exit(main())
