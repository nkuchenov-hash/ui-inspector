"""UI Inspector: read-only repository and browser checks."""
import argparse, datetime, hashlib, html, json, os, re, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit
from accessibility import scan as axe_scan
from browser_metrics import OBSERVER, layout_shift
from elements import capture_controls
from design_review import capture_design, build_checklists
from vibe_catalog import capture as capture_vibe, build_coverage
from motion_evidence import capture_motion
from audit_results import STATUSES, result as item, release_gate
from rule_registry import annotate
from repository_inventory import inventory
from skill_usage import verify as verify_skill_usage
from scenarios import authorized, validate as validate_scenarios, run_scenarios, run_network_scenarios

VERSION="0.5.0-dev"
EMULATION = {
    "mobile-landscape": {"width": 844, "height": 390, "mobile": True},
    "mobile-dark": {"width": 390, "height": 844, "mobile": True, "color_scheme": "dark"},
    "mobile-reduced-motion": {"width": 390, "height": 844, "mobile": True, "reduced_motion": "reduce"},
    "desktop-dark": {"width": 1280, "height": 900, "mobile": False, "color_scheme": "dark"},
}
DEFAULTS={"web":["mobile-native","break-ui","emil-design-eng","review-animations","animation-performance"],"expo":["animate-expo","break-ui"],"native":[],"unknown":[]}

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
    rows.extend(verify_skill_usage(root,cfg.get("required_skills",DEFAULTS[platform])))
    if not cfg.get("design_checks"): rows.append(item("DESIGN.TOKENS","NOT TESTED","Project-specific checks required.",severity="advisory"))
    if platform=="unknown": rows.append(item("PROFILE","NOT TESTED","Explicit platform configuration required."))
    return platform,rows

JS=r"""() => {
const w=document.documentElement.clientWidth,h=document.documentElement.clientHeight;
const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&r.bottom>0&&r.top<h&&r.right>0&&r.left<w&&s.visibility!=='hidden'&&s.display!=='none'};
const desc=e=>({tag:e.tagName.toLowerCase(),id:e.id,label:(e.getAttribute('aria-label')||e.textContent||'').trim().slice(0,100),width:Math.round(e.getBoundingClientRect().width),height:Math.round(e.getBoundingClientRect().height)});
const controls=[...document.querySelectorAll('button,a[href],input,select,textarea,[role=button]')].filter(visible);
return {clientWidth:w,scrollWidth:document.documentElement.scrollWidth,controls:controls.length,small:controls.filter(e=>{const r=e.getBoundingClientRect();return r.width<44||r.height<44}).map(desc).slice(0,40),inputs:[...document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]),textarea,select')].filter(visible).filter(e=>parseFloat(getComputedStyle(e).fontSize)<16).map(desc).slice(0,40),viewport:document.querySelector('meta[name=viewport]')?.content||'',broken:[...document.images].filter(e=>e.complete&&!e.naturalWidth&&visible(e)).length};
}"""

def design_checks(page,cfg,scope,pic):
    rows=[]
    for i,rule in enumerate(cfg.get("design_checks",[])):
        name=rule.get("id",f"DSG-{i+1}")
        selector=rule["selector"]; prop=rule["property"]; expected=rule["expected"]
        severity = "advisory" if name.startswith("PREF.") else "required"
        loc=page.locator(selector); count=loc.count()
        if not count:
            rows.append(item(name,"NOT TESTED","No elements match design selector",selector,scope,severity))
            continue
        values=loc.evaluate_all("(els, prop) => els.map(e=>getComputedStyle(e).getPropertyValue(prop).trim())",prop)
        allowed=expected if isinstance(expected,list) else [expected]
        bad=sorted(set(v for v in values if v not in allowed))
        rows.append(item(name,"FAIL" if bad else "PASS",f"{selector} / {prop}: {count} matched; unexpected values: {bad}",pic,scope,severity))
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
            item("A11Y.FULL","NOT TESTED","Keyboard, assistive technology and manual accessibility checks pending",scope=scope,severity="advisory")]

def browser(base,cfg,out,fixture=None,auth_cookie=None,read_only_network=False,allow_scenarios=False):
    if not base and fixture is None: return [item("WEB.RUN","NOT TESTED","No running URL provided.")]
    if fixture is None and (urlsplit(base).scheme not in ("http","https") or not urlsplit(base).hostname or urlsplit(base).username): raise ValueError("HTTP(S) URL without credentials required")
    routes=cfg.get("routes",["/"]); widths=cfg.get("widths",[320,360,390,430,1280])
    if not isinstance(routes,list) or not routes or not isinstance(widths,list) or not widths:
        return [item("WEB.COVERAGE","NOT TESTED","Nonempty route and viewport inventories required.")]
    if any(type(w) is not int or not 240<=w<=3840 for w in widths): raise ValueError("Invalid viewport width")
    if len(set(widths))!=len(widths): raise ValueError("Duplicate viewport widths")
    extra = cfg.get("browser_profiles", [])
    if not isinstance(extra, list) or any(not isinstance(p, str) or p not in EMULATION for p in extra):
        raise ValueError("Invalid browser profile")
    if len(set(extra)) != len(extra):
        raise ValueError("Duplicate browser profiles")
    matrix = [("", {"width": w, "height": 844 if w < 600 else 900, "mobile": w < 600})
              for w in widths] + [(p, EMULATION[p]) for p in extra]
    if len(routes) * len(matrix) > 300: raise ValueError("Maximum 300 route and viewport combinations per audit")
    if any(not isinstance(route,str) or not route.startswith("/") or route.startswith("//") or "\\" in route for route in routes):
        raise ValueError("Invalid route")
    if len(set(routes))!=len(routes): raise ValueError("Duplicate routes")
    enabled = authorized(base, fixture, allow_scenarios) and not auth_cookie
    if allow_scenarios and not enabled: raise ValueError("Scenarios require an unauthenticated local test environment")
    scenarios = validate_scenarios(cfg.get("scenarios", [])) if enabled else []
    if any(s["route"] not in routes for s in scenarios): raise ValueError("Scenario route missing from route inventory")
    if enabled and fixture is None: read_only_network=True
    from playwright.sync_api import sync_playwright
    rows=[]; out.mkdir(parents=True,exist_ok=True)
    if not any(spec["mobile"] for _, spec in matrix): rows.append(item("WEB.MOBILE","NOT TESTED","No mobile viewport configured."))
    with sync_playwright() as pw:
        opts={"headless":True}
        if os.getenv("UI_INSPECTOR_CHROMIUM"): opts["executable_path"]=os.environ["UI_INSPECTOR_CHROMIUM"]
        try: b=pw.chromium.launch(**opts)
        except Exception as e: return [item("WEB.RUN","NOT TESTED",str(e))]
        for ri,route in enumerate(routes):
            for profile, spec in matrix:
                width, height, mobile = spec["width"], spec["height"], spec["mobile"]
                scope = f"{route} @ {width}px" + (f" ({profile})" if profile else "")
                stem = f"{ri}-{width}" + (f"-{profile}" if profile else "")
                overrides = {key: spec[key] for key in ("color_scheme", "reduced_motion") if key in spec}
                ctx = b.new_context(viewport={"width": width, "height": height}, is_mobile=mobile,
                                    has_touch=mobile, device_scale_factor=1,
                                    service_workers="block" if read_only_network else "allow", **overrides)
                if read_only_network and base:
                    origin = urlsplit(base)
                    ctx.set_default_timeout(10000)
                    def limit_network(route):
                        request = route.request
                        target = urlsplit(request.url)
                        if (target.scheme, target.netloc) != (origin.scheme, origin.netloc) or request.method not in ("GET", "HEAD"):
                            route.abort()
                            return
                        try:
                            response = route.fetch(max_redirects=0, timeout=10000)
                            if response.status in (301, 302, 303, 307, 308):
                                route.abort()
                            else:
                                route.fulfill(response=response)
                        except Exception:
                            route.abort()
                    ctx.route("**/*", limit_network)
                    ctx.route_web_socket("**/*", lambda connection: connection.close())
                if auth_cookie:
                    ctx.add_cookies([auth_cookie])
                ctx.add_init_script(f"({OBSERVER})()")
                page=ctx.new_page(); errors=[]; page.on("pageerror",lambda e: errors.append(str(e)))
                pic=f"screen-{stem}.png"
                try:
                    if fixture is not None: page.set_content(fixture,wait_until="load",timeout=20000); response=None
                    else: response=page.goto(base.rstrip("/")+route,wait_until="load",timeout=20000)
                    if fixture is not None: page.evaluate(OBSERVER)
                    if cfg.get("_storybook"):
                        try:
                            page.locator("#storybook-root").wait_for(state="visible",timeout=10000)
                            ready=page.locator("#storybook-root").evaluate("(e)=>!!(e.textContent.trim() || e.children.length)")
                            error=page.locator(".sb-show-errordisplay").count()>0 and page.locator(".sb-show-errordisplay").first.is_visible()
                            rows.append(item("STORY.RENDER","FAIL" if error or not ready else "PASS","Story preview root rendered without visible Storybook error",pic,scope))
                        except Exception:
                            rows.append(item("STORY.RENDER","NOT TESTED","Story preview root not confirmed",pic,scope))
                    rows.append(layout_shift(page,scope,out,stem))
                    page.screenshot(path=str(out/pic),animations="disabled",timeout=10000)
                    d=page.evaluate(JS)
                    if fixture is None:
                        ok=response is not None and 200<=response.status<400
                        rows.append(item("WEB.HTTP","PASS" if ok else "FAIL",f"HTTP {response.status if response else 'unknown'}",pic,scope))
                        if not ok: continue
                    capture_controls(page, out, stem)
                    rows+=capture_design(page,scope,out,stem,mobile,cfg,allow_interactions=enabled)
                    rows+=capture_vibe(page,scope,out,stem,cfg)
                    rows+=capture_motion(page,scope,out,stem,cfg,enabled)
                    if cfg.get("_visual_dir"):
                        from visual import check
                        diff=f"diff-{stem}.png"
                        approved=f"baseline-{stem}.png"
                        v=check(out/pic,Path(cfg["_visual_dir"]),scope,out/diff,cfg["name"],cfg.get("visual_channel_tolerance",16),cfg.get("visual_changed_limit",0.005), evidence_copy=out/approved)
                        refs = [pic]
                        if v["status"] in ("PASS", "FAIL"):
                            refs.append(approved)
                        if v["ratio"] is not None:
                            refs.append(diff)
                        evidence = " | ".join(refs)
                        rows.append(item("VIS-001",v["status"],v["reason"],evidence,scope))
                    rows+=design_checks(page,cfg,scope,pic)
                    rows+=accessibility_hints(page,scope,pic)
                    rows.append(axe_scan(page,scope,out,stem))
                    overflow=max(0,d["scrollWidth"]-d["clientWidth"])
                    rows.append(item("MOB-002","FAIL" if overflow>1 else "PASS",f"Horizontal overflow: {overflow}px",pic,scope))
                    rows.append(item("WEB.JS","FAIL" if errors else "PASS",f"Uncaught JS errors: {len(errors)}",pic,scope))
                    rows.append(item("WEB.IMAGES","FAIL" if d["broken"] else "PASS",f"Broken visible images: {d['broken']}",pic,scope))
                    if mobile:
                        rows.append(item("WEB.VIEWPORT","PASS" if "width=device-width" in d["viewport"].replace(" ","").lower() else "FAIL","Viewport declaration",pic,scope))
                        rows.append(item("MOB-001","NOT TESTED" if not d["controls"] else "REVIEW" if d["small"] else "PASS",f"Controls below 44x44 CSS px: {len(d['small'])}",pic+" | "+json.dumps(d["small"],ensure_ascii=False),scope,"advisory"))
                        rows.append(item("WEB.INPUTS","REVIEW" if d["inputs"] else "PASS",f"Visible inputs below 16px: {len(d['inputs'])}",pic+" | "+json.dumps(d["inputs"],ensure_ascii=False),scope,"advisory"))
                    if scenarios:
                        rows.extend(run_network_scenarios(ctx,base,scenarios,route,scope,out,stem))
                        ctx.unroute_all(behavior="wait")
                        ctx.route("**/*", lambda route: route.abort())
                        ctx.set_offline(True)
                        rows.extend(run_scenarios(page,scenarios,route,scope,out,stem,mobile))
                except Exception as e: rows.append(item("WEB.SCREEN","NOT TESTED",str(e),scope=scope))
                finally: ctx.close()
        b.close()
    if not cfg.get("_visual_dir"): rows.append(item("VIS-001","NOT TESTED","No approved visual baseline configured.",severity="advisory"))
    for id,msg in [("WEB.DEVICE","Physical device not tested."),("WEB.GESTURES","Opt-in local touch scenarios needed."),("WEB.MOTION","Opt-in lab frame sampling needed."),("UX.STRESS","Opt-in local text scenarios needed.")]:
        if not any(r["id"]==id for r in rows): rows.append(item(id,"NOT TESTED",msg,severity="advisory"))
    return rows

def report(out,doc):
    out.mkdir(parents=True,exist_ok=True)
    (out/"report.json").write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
    esc=lambda x:html.escape(str(x),quote=True)
    from panel_views import STYLE, table
    sections = {status: [] for status in STATUSES}
    for r in doc["checks"]:
        evidence = []
        refs = r["evidence"].split(" | ")
        for ref in refs:
            if re.fullmatch(r"(?:screen|diff|baseline)-\d+-\d+(?:-[a-z-]+)?\.png|(?:axe|layout|vibe|design)-\d+-\d+(?:-[a-z-]+)?\.json|motion-\d+-\d+(?:-[a-z]+)?-[a-z0-9-]+\.(?:png|json)|scenario-\d+-\d+(?:-[a-z-]+)?-[a-z0-9][a-z0-9_-]{0,39}\.(?:png|json)|native-(?:screen\.png|metadata\.json|hierarchy\.json)|lighthouse-report\.json|maestro-report\.xml", ref) and (out/ref).is_file():
                label = {"screen": "Current", "diff": "Pixel diff", "baseline": "Baseline",
                         "axe": "Accessibility results", "layout": "Layout shifts", "vibe": "Vibe Cat measurements", "design": "Design measurements", "motion": "Motion evidence", "scenario": "Scenario evidence", "native": "Native evidence", "lighthouse": "Lighthouse evidence", "maestro": "Maestro report"}[ref.split("-")[0]]
                evidence.append(f'<a href="{ref}">{label}</a>')
            else:
                evidence.append(esc(ref))
        row = "<tr>" + "".join("<td>" + esc(r[k]) + "</td>" for k in ("id", "scope", "message"))
        sections[r["status"]].append(row + "<td>" + " ".join(evidence) + "</td></tr>")
    links, groups = [], []
    for index, (status, findings) in enumerate(sections.items()):
        if not findings:
            continue
        links.append(f'<a href="#checks-{index}">{esc(status)} ({len(findings)})</a>')
        groups.append(f'<section id="checks-{index}"><h2>{esc(status)}</h2>'
                      f'<div class="scroll" tabindex="0" role="region" aria-label="{esc(status)} checks">'
                      '<table><thead><tr><th scope="col">Rule</th><th scope="col">Scope</th>'
                      '<th scope="col">Result</th><th scope="col">Evidence</th></tr></thead><tbody>'
                      + "".join(findings) + "</tbody></table></div></section>")
    status_links = " · ".join(links)
    inventory_view = ""
    if doc.get("inventory"):
        groups_view = []
        for label, group in doc["inventory"].items():
            if label == "skill_name_collisions":
                continue
            paths = "".join(f"<li><code>{esc(path)}</code></li>" for path in group["sample"])
            groups_view.append(f'<h3>{esc(label.replace("_", " ").capitalize())} ({group["count"]})</h3><ul>{paths}</ul>')
        if groups_view:
            inventory_view = '<details><summary>Repository inventory</summary>' + "".join(groups_view) + '</details>'
    review=doc.get('design_review',{})
    checklist_view=''
    if review:
        (out/'checklists.json').write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding='utf-8')
        checklist_view='<section><h2>Design review checklist</h2><p>'+esc(review['design_verdict'])+'</p>'+table(('Skill','Status','Source','Scope'),((r['skill'],r['status'],r['source'],r['reason']) for r in review['skills']),'Skill coverage')+table(('Rule','Source','Results','Criterion'),((r['id'],r['source'],r['counts'],r['criterion']) for r in review['checks']),'Audit checklist')+'</section><section><h2>Improvement checklist</h2>'+table(('Priority','Rule','Action','Open findings','Retest'),((r['priority'],r['id'],r['action'],len(r['findings']),r['retest']) for r in review['improvements']),'Improvement checklist')+'<p><a href="checklists.json">Full checklist and evidence references</a></p></section>'
    (out/"index.html").write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>Audit · UI Inspector</title><style>{STYLE}</style></head>'
        f'<body><main><h1>{esc(doc["project"])}</h1><p>{esc(doc["verdict"])}</p>'
        f'<p>Source commit <code>{esc(doc["commit"])}</code></p><p>{status_links}</p>'
        + checklist_view + inventory_view + "".join(groups) + "</main></body></html>", encoding="utf-8")

def run(root,cfg,base,out,*,auth_cookie=None,read_only_network=False,allow_scenarios=False,native_session=None,extra_checks=None):
    cfg={**cfg,"name":cfg.get("name",root.name)}
    cfg.pop("_visual_dir",None)
    if cfg.get("visual_baseline"): cfg["_visual_dir"]=str(inside(root,cfg["visual_baseline"]))
    platform,rows=repository(root,cfg)
    if native_session:
        if platform not in ("expo","native") or base: raise ValueError("Appium capture requires a native/expo profile and no web URL")
        from native_audit import snapshot
        rows+=snapshot(native_session["endpoint"],native_session["session"],out,native_session.get("include_hierarchy",False))
    elif platform=="web":
        try: rows+=browser(base,cfg,out,auth_cookie=auth_cookie,read_only_network=read_only_network,allow_scenarios=allow_scenarios)
        except ImportError: rows.append(item("WEB.RUN","NOT TESTED","Install Playwright."))
    else: rows.append(item("RUNTIME","NOT TESTED","Runtime adapter unavailable."))
    try: commit=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError): commit="unknown"
    policy = cfg.get("release_gate", {})
    required = policy.get("required_rules", [])
    if not isinstance(required, list) or any(not isinstance(rule, str) or not rule for rule in required):
        raise ValueError("release_gate.required_rules must be a list of rule IDs")
    repo_inventory = inventory(root)
    names = repo_inventory["skill_name_collisions"]
    if names:
        rows.append(item("SKILL.DUPLICATE", "REVIEW", "Multiple skills share the same directory name.",
                         json.dumps(names, ensure_ascii=False), severity="advisory"))
    if extra_checks:
        rows.extend(extra_checks())
    verdict, gate = release_gate(rows, required)
    annotate(rows, {rule.get("id", f"DSG-{i + 1}") for i, rule in enumerate(cfg.get("design_checks", []))})
    doc=dict(version=VERSION,project=cfg.get("name",root.name),platform=platform,commit=commit,timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),verdict=verdict,gate=gate,inventory=repo_inventory,checks=rows)
    doc['design_review']=build_checklists(doc)
    doc['design_review']['vibe_catalog']=build_coverage(doc,cfg)
    report(out,doc);return doc

def main():
    p=argparse.ArgumentParser();p.add_argument("repository",type=Path);p.add_argument("--url");p.add_argument("--out",type=Path,required=True);p.add_argument("--config",type=Path);p.add_argument("--gate",action="store_true");p.add_argument("--same-origin-read-only",action="store_true");p.add_argument("--scenarios",action="store_true",help="Opt in to bounded scenarios on a disposable local test app");p.add_argument("--appium-endpoint");p.add_argument("--appium-session");p.add_argument("--include-native-hierarchy",action="store_true");p.add_argument("--maestro-report",type=Path,help="Explicitly import a private Maestro JUnit report");a=p.parse_args()
    root=a.repository.resolve()
    if not root.is_dir(): p.error("Repository not found")
    c=a.config or root/"ui-inspector.json";cfg=json.loads(c.read_text(encoding="utf-8")) if c.is_file() else {}
    if bool(a.appium_endpoint)!=bool(a.appium_session) or (a.include_native_hierarchy and not a.appium_session): p.error("Supply both Appium endpoint and existing session ID")
    native={"endpoint":a.appium_endpoint,"session":a.appium_session,"include_hierarchy":a.include_native_hierarchy} if a.appium_session else None
    def extra():
        if not a.maestro_report:return []
        from toolkit import maestro_rows
        rows=maestro_rows(a.maestro_report)
        import shutil
        a.out.mkdir(parents=True,exist_ok=True)
        target=a.out/"maestro-report.xml"
        if target.exists():raise ValueError("Use a fresh output directory")
        shutil.copyfile(a.maestro_report,target)
        for row in rows:row["evidence"]=target.name
        return rows
    doc=run(root,cfg,a.url,a.out.resolve(),read_only_network=a.same_origin_read_only,allow_scenarios=a.scenarios,native_session=native,extra_checks=extra);print(doc["verdict"]);print(a.out/"index.html")
    return int(a.gate and doc["verdict"] in ("BLOCK","INCOMPLETE"))
if __name__=="__main__": sys.exit(main())
