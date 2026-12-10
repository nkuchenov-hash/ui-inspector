"""Vibe Cat: pinned source inventory, scoped executable checks and honest per-skill coverage.

The catalog is read-only. Source documents are fetched only by the explicit
prepare command; upstream commands, scripts and installation instructions are
never executed. The public report contains provenance and results, not source
document bodies.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from audit_results import result

REGISTRY=Path(__file__).parent/"registry"/"vibe-cat.json"
RULES={
 "VIBE.TYPE":("Design Taste / taste-typography; UI Skills / baseline-ui","Review rendered text roles below the product type scale. Keep data/caption exceptions explicit; increase essential labels rather than all text."),
 "VIBE.MOTION":("UI Skills / baseline-ui; Design Taste / taste-motion","Review declared control transitions above 200ms, broad 'all' and layout properties. Preserve intended internal optical feedback; measure real motion separately."),
 "VIBE.COPY":("Deslop / sasha; 04-typography","Review actual Russian interface labels: unnecessary terminal punctuation and missing nonbreaking spaces after single-letter prepositions. Preserve meaning, keys and technical identifiers."),
 "VIBE.LABEL":("UI Skills / baseline-ui; Vercel / web-design-guidelines","Give actionable controls an accessible name; inspect name calculation and keyboard behavior separately."),
 "VIBE.TOKEN":("Design Taste / taste-design-system; Deslop / primitives","Review the measured type scale and role consistency against DESIGN.md. A count of values is a diagnostic signal, not proof of a broken design system."),
 "VIBE.META":("UI Skills / fixing-metadata; Vercel / web-design-guidelines","Verify the document title and language declaration for the actual rendered web document."),
}
SCOPES={
 "web":"Web interface audit",
 "copy":"Interface copy",
 "russian-copy":"Russian interface copy",
 "process":"Development and verification process",
 "genre":"Alternative design direction; select deliberately",
 "text-motion":"Animated text treatment",
 "react":"React-specific code",
 "react-native":"React Native code",
 "3d":"Three-dimensional asset construction",
 "video":"Product video production",
 "diagram":"Architecture/process diagram",
 "sound":"Intentional interface sound",
 "brand":"Brand/mascot creation",
 "discovery":"Skill discovery",
 "task":"Specialized construction task",
}
def catalog():
    return json.loads(REGISTRY.read_text(encoding="utf-8"))

def safe_path(root,relative):
    if not isinstance(relative,str) or not re.fullmatch(r"[A-Za-z0-9_./-]+",relative) or relative.startswith("/") or ".." in Path(relative).parts:
        raise ValueError("Invalid source document path")
    path=(root/relative).resolve()
    if not path.is_relative_to(root.resolve()):raise ValueError("Source path escaped cache")
    return path

def entries(data=None):
    data=data or catalog()
    for family in data["families"]:
        for skill in family["skills"]:
            yield family,skill

def download_sources(cache):
    cache=Path(cache).resolve();cache.mkdir(parents=True,exist_ok=True)
    jobs={}
    for family,skill in entries():
        for path in [skill["path"],*skill.get("refs",[])]:
            jobs[(family["id"],path)]=family
    def fetch(job):
        (family_id,path),f=job
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",f["repository"]) or not re.fullmatch(r"[0-9a-f]{40}",f["revision"]):
            raise ValueError("Unpinned source")
        target=safe_path(cache/family_id/f["revision"],path)
        url="https://raw.githubusercontent.com/"+f["repository"]+"/"+f["revision"]+"/"+quote(path,safe="/")
        record={"family":family_id,"path":path,"revision":f["revision"],"url":url}
        try:
            request=Request(url,headers={"User-Agent":"UI-Inspector-pinned-skill-reader/1"})
            with urlopen(request,timeout=25) as response:
                raw=response.read(1_000_001)
            if not raw or len(raw)>1_000_000:raise ValueError("Empty or oversized source")
            raw.decode("utf-8")
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            record.update(status="LOADED",sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
        except Exception as error:
            if target.is_file():target.unlink()
            record.update(status="NOT AVAILABLE",error=type(error).__name__)
        return record
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        manifest=list(pool.map(fetch,jobs.items()))
    (cache/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Vibe Cat source documents:",sum(r["status"]=="LOADED" for r in manifest),"/",len(manifest))
    return manifest

def source_documents(cache=None):
    """Read verified cached bytes and metadata; do not expose source content in reports."""
    cache=cache or os.getenv("UI_INSPECTOR_VIBE_CACHE","")
    manifest={}
    if cache and (Path(cache)/"manifest.json").is_file():
        for r in json.loads((Path(cache)/"manifest.json").read_text(encoding="utf-8")):
            manifest[(r["family"],r["revision"],r["path"])]=r
    docs={}
    for family,skill in entries():
        for path in [skill["path"],*skill.get("refs",[])]:
            key=(family["id"],family["revision"],path)
            if key in docs:continue
            base={"family":key[0],"revision":key[1],"path":path,"url":"https://github.com/"+family["repository"]+"/blob/"+family["revision"]+"/"+quote(path,safe="/"),"status":"NOT AVAILABLE"}
            old=manifest.get(key,{})
            if cache and old.get("status")=="LOADED":
                target=safe_path(Path(cache)/key[0]/key[1],path)
                if target.is_file() and target.stat().st_size<=1_000_000:
                    raw=target.read_bytes();digest=hashlib.sha256(raw).hexdigest()
                    if digest==old.get("sha256"):
                        base.update(status="LOADED",sha256=digest,bytes=len(raw),text=raw.decode("utf-8"))
            docs[key]=base
    return docs

def applies(family,skill,cfg,doc):
    scope=skill["scope"];name=family["id"]+"/"+skill["name"]
    overrides=cfg.get("catalog_skill_overrides",{})
    if name in overrides:
        value=overrides[name]
        if not isinstance(value,dict) or not isinstance(value.get("applicable"),bool) or not str(value.get("reason","")).strip():
            raise ValueError("Catalog override requires applicable boolean and a reason")
        return value["applicable"],value["reason"]
    caps=set(cfg.get("catalog_capabilities",[]))
    platform=doc.get("platform",cfg.get("platform","unknown"))
    if scope=="web":return platform=="web",SCOPES[scope]
    if scope=="process":return True,"Development quality process; needs independent execution evidence"
    if scope=="copy":return platform=="web" or "copy" in caps,SCOPES[scope]
    if scope=="russian-copy":
        return "russian-copy" in caps or any(r["id"]=="VIBE.COPY" and r["status"]!="N/A" for r in doc.get("checks",[])),SCOPES[scope]
    if scope=="genre":return skill["name"] in cfg.get("catalog_genres",[]),"Optional style pack, never overrides approved design identity"
    return scope in caps or name in cfg.get("catalog_selected_skills",[]),SCOPES.get(scope,scope)+"; not requested unless selected or detected"

# Bounded read-only DOM measurements. These are narrow probes, not a visual
# or accessibility certificate. The project fixture wrapper can be excluded
# explicitly by a root selector; absent roots never produce PASS.
MEASURE="""selector => {
 const root=document.querySelector(selector);
 if(!root)return {missing:true};
 const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility==='visible'&&r.bottom>0&&r.right>0&&r.top<innerHeight&&r.left<innerWidth};
 const id=e=>e.tagName.toLowerCase()+(e.id?'#'+e.id:'')+(typeof e.className==='string'&&e.className?'.'+e.className.trim().split(/\\s+/).slice(0,3).join('.'):'');
 const text=e=>(e.innerText||e.textContent||'').trim().replace(/\\s+/g,' ').slice(0,200);
 const name=e=>{const ids=(e.getAttribute('aria-labelledby')||'').split(/\\s+/).filter(Boolean);
  return (e.getAttribute('aria-label')||ids.map(x=>document.getElementById(x)?.textContent||'').join(' ')||Array.from(e.labels||[]).map(x=>x.textContent).join(' ')||text(e)||e.getAttribute('title')||e.getAttribute('alt')||(e.matches('input[type=submit],input[type=button]')?e.getAttribute('value'):'')||'').trim().slice(0,200)};
 const controls=Array.from(root.querySelectorAll('button,a[href],input,select,textarea,[role=button],[role=switch],[role=checkbox]')).filter(visible).filter(e=>!e.disabled&&e.getAttribute('aria-hidden')!=='true');
 const nodes=Array.from(root.querySelectorAll('h1,h2,h3,h4,p,label,small,span,strong,button,a[href],input,select,textarea,kbd')).filter(visible);
 let type=[],motion=[],copy=[],unnamed=[],fonts=new Map(),weights=new Map(),colors=new Map(),labels=[],russian=false;
 for(const e of nodes){
  if(e.children.length&& !e.matches('button,input,select,textarea'))continue;
  const t=text(e)||name(e);if(!t)continue;
  const s=getComputedStyle(e),size=parseFloat(s.fontSize);
  if(/[А-Яа-яЁё]/.test(t))russian=true;
  const add=(m,k)=>m.set(k,(m.get(k)||0)+1);
  add(fonts,s.fontSize);add(weights,s.fontWeight);add(colors,s.color);
  const metadata=e.matches('small,kbd')||/caption|muted|hint|count|footer|meta/i.test(String(e.className));
  const body=e.matches('p')&&!metadata;
  if((size<12&&!metadata)||(body&&size<14))type.push({element:id(e),text:t,font:s.fontSize,role:body?'body':'label',threshold:body?14:12});
 }
 for(const e of controls){
  const n=name(e),t=text(e),s=getComputedStyle(e);
  if(!n)unnamed.push({element:id(e)});
  const props=s.transitionProperty.split(',').map(p=>p.trim()),duration=s.transitionDuration.split(',').map(d=>parseFloat(d)*(d.trim().endsWith('ms')?1:1000));
  const risk=props.map((p,i)=>({property:p,ms:duration[i%duration.length]})).filter(x=>x.ms>0&&(x.property==='all'||['width','height','top','left','margin','padding'].some(p=>x.property===p||x.property.startsWith(p+'-'))||x.ms>200));
  if(risk.length)motion.push({element:id(e),label:n,transitions:risk});
  if(t&&/[А-Яа-яЁё]/.test(t)&&t.length<=100&&e.matches('button,a[href],[role=button]')){
   if(/[.!]$/.test(t)&&!/(?:вкл|выкл|мин|сек|ч|тыс|млн)\\.$/i.test(t)&&!/^https?:/.test(t))copy.push({element:id(e),text:t,kind:'terminal punctuation'});
   const raw=(e.innerText||e.textContent||'').trim();
   if(/(?:^|\\s)[вксоуВКСОУ] [А-Яа-яЁё]/.test(raw))copy.push({element:id(e),text:t,kind:'ordinary space after single-letter preposition'});
   labels.push(t);
  }
 }
 return {missing:false,scope:selector,controlCount:controls.length,textCount:[...fonts.values()].reduce((a,b)=>a+b,0),russian,labels:labels.slice(0,120),type:type.slice(0,120),motion:motion.slice(0,120),copy:copy.slice(0,120),unnamed:unnamed.slice(0,120),fontSizes:Object.fromEntries(fonts),fontWeights:Object.fromEntries(weights),textColors:Object.fromEntries(colors),title:document.title,lang:document.documentElement.lang};
}"""

def capture(page,scope,out,stem,cfg):
    selector=cfg.get("catalog_root_selector","body")
    d=page.evaluate(MEASURE,selector)
    filename=f"vibe-{stem}.json";evidence=f"screen-{stem}.png | {filename}"
    (out/filename).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
    if d.get("missing"):
        return [result(rule,"NOT TESTED","Configured application root is missing",evidence,scope,"advisory") for rule in RULES]
    rows=[]
    for rule,key,label,n in (("VIBE.TYPE","type","text-role candidates",d["textCount"]),("VIBE.MOTION","motion","declared transition candidates",d["controlCount"]),("VIBE.LABEL","unnamed","controls with no name from the limited DOM probe",d["controlCount"])):
        findings=d[key]
        rows.append(result(rule,"NOT TESTED" if not n else "REVIEW" if findings else "PASS",f"{len(findings)} {label}; inspected {n}; "+", ".join(x["element"] for x in findings[:4]),evidence,scope,"advisory"))
    rows.append(result("VIBE.COPY","N/A" if not d["russian"] else "NOT TESTED" if not d["labels"] else "REVIEW" if d["copy"] else "PASS",f"{len(d['copy'])} Russian UI-copy candidates in {len(d['labels'])} sampled action labels",evidence,scope,"advisory"))
    sizes=len(d["fontSizes"]);weights=len(d["fontWeights"])
    rows.append(result("VIBE.TOKEN","NOT TESTED" if not d["textCount"] else "REVIEW" if sizes>5 or weights>3 else "PASS",f"Measured {sizes} text sizes and {weights} weights. Compare role usage to approved design tokens; this is a bounded diagnostic, not design approval.",evidence,scope,"advisory"))
    rows.append(result("VIBE.META","PASS" if d["title"].strip() and d["lang"].strip() else "REVIEW","Document title and language declarations: "+("present" if d["title"].strip() and d["lang"].strip() else "missing or empty"),evidence,scope,"advisory"))
    return rows

def priority(family,skill):
    if family["id"] in ("impeccable","unslop"):return 1
    if skill["name"] in ("design-taste","taste-design-review","frontend-design","improve-ui","baseline-ui"):return 2
    return 3

def review_phase(family,skill):
    if skill["scope"]=="process":return "process"
    if priority(family,skill)<=2:return "composition"
    if skill["scope"] in ("copy","russian-copy"):return "copy"
    return "specialist"

def build_coverage(doc,cfg=None,cache=None):
    cfg=cfg or {};data=catalog();docs=source_documents(cache)
    by=defaultdict(list)
    for row in doc.get("checks",[]):by[row["id"]].append(row)
    result_families=[]
    for f in data["families"]:
        units=[]
        for s in f["skills"]:
            selected,reason=applies(f,s,cfg,doc)
            source_rows=[]
            for path in [s["path"],*s.get("refs",[])]:
                d=docs[(f["id"],f["revision"],path)]
                source_rows.append({k:v for k,v in d.items() if k!="text"})
            loaded=sum(r["status"]=="LOADED" for r in source_rows)
            used=[]
            for rule in s.get("rules",[]):
                rows=by.get(rule,[])
                counted=Counter(r["status"] for r in rows)
                evidence=[r for r in rows if r["status"] in ("PASS","REVIEW","FAIL") and r.get("evidence")]
                used.append({"id":rule,"counts":dict(counted),"executed":len(evidence),"example_scopes":[r["scope"] for r in evidence[:3]]})
            executed=sum(r["executed"] for r in used)
            # Even a successful mapped probe is only one part of a Skill.
            status="N/A" if not selected else "NOT AVAILABLE" if loaded!=len(source_rows) else "PARTIAL" if executed else "NOT TESTED"
            units.append({"name":s["name"],"scope":s["scope"],"applicable":selected,"reason":reason,"priority":priority(f,s),"phase":review_phase(f,s),
                          "status":status,"source_status":"LOADED" if loaded==len(source_rows) else "NOT AVAILABLE",
                          "sources":source_rows,"mapped_checks":used,"unverified":"Full source-specific review and remaining instructions are not certified."})
        result_families.append({"id":f["id"],"name":f["name"],"repository":f["repository"],"revision":f["revision"],"license":f["license"],"note":f.get("note",""),"skills":units})
    units=[s for f in result_families for s in f["skills"]]
    return {"schemaVersion":1,"catalogUrl":data["catalogUrl"],"families":result_families,
            "summary":{"families":len(result_families),"skills":len(units),"documents":len(docs),"loaded_documents":sum(r["status"]=="LOADED" for r in docs.values()),"applicable":sum(s["applicable"] for s in units),"status_counts":dict(Counter(s["status"] for s in units))},
            "verdict":"REVIEW REQUIRED","policy":data["policy"]}

def source_review_units(cfg,doc,cache=None):
    """Full source text per applicable Skill for an explicitly authorized reviewer.

    This is not a single compressed prompt. Each unit is independent; missing
    documents remain explicit. Callers must store criterion-level proof before
    changing coverage. No source text is published by build_coverage.
    """
    docs=source_documents(cache)
    for f,s in sorted(entries(),key=lambda pair:(priority(*pair),pair[0]["id"],pair[1]["name"])):
        active,reason=applies(f,s,cfg,doc)
        if not active:continue
        yield {"id":f["id"]+"/"+s["name"],"scope":s["scope"],"reason":reason,"rules":s["rules"],"priority":priority(f,s),"phase":review_phase(f,s),
               "documents":[docs[(f["id"],f["revision"],path)] for path in [s["path"],*s.get("refs",[])]]}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prepare",type=Path,required=True,help="Fetch pinned Markdown source files into a private cache")
    a=p.parse_args();download_sources(a.prepare)
