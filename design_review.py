"""Evidence-based design checklist. Automated proxies never certify aesthetic quality."""
import json
from pathlib import Path
from collections import Counter, defaultdict
from audit_results import result
from rule_registry import sources, skill_matrix
from vibe_catalog import RULES as VIBE_RULES

# Curated, scoped interpretations of the pinned guidance, not upstream script execution.
CRITERIA = {
    "DESIGN.SELECT.CLIP": ("better-design / UI Skills", "Check selected and longest option against available native select text area; account for arrow and padding."),
    "DESIGN.CLIP": ("better-design", "Inspect visible text clipping; preserve content without hiding it."),
    "DESIGN.TYPE": ("ui-ux-pro-max", "Review text smaller than 12 CSS px; distinguish captions from essential labels."),
    "DESIGN.TARGETS": ("mobile-native", "Review interactive target sizes and spacing; prefer 44 CSS px on touch."),
    "DESIGN.FOCUS": ("apple-design", "Verify visible keyboard focus and predictable press response."),
    "DESIGN.MOTION": ("review-animations", "Prefer short, purposeful transitions; avoid unbounded or layout animation."),
    "DESIGN.REDUCED": ("apple-design", "Respect reduced-motion preference on moving controls."),
    "DESIGN.SHAPE": ("better-design", "Compare peer geometry, spacing and alignment with the declared design contract."),
    "DESIGN.HIERARCHY": ("impeccable", "Inspect primary action, readable hierarchy, density and competing decoration in the actual capture."),
    "DESIGN.COHERENCE": ("ui-ux-pro-max", "Review typography, semantic colors and component consistency against product identity."),
    "DESIGN.TASTE": ("learn-taste", "Compare the capture with approved preferences and reference; do not silently replace the intended aesthetic."),
    "DESIGN.REFERENCE": ("cue-design", "Review the selected visual reference and its fit; reference-only, not an installed package."),
    "DESIGN.PRESS": ("apple-design", "Verify immediate pointer-down feedback, continuity and reversible interaction in motion evidence."),
    "DESIGN.STRESS": ("break-ui", "Verify long, empty and extreme content in controlled scenarios."),
}
CRITERIA.update(VIBE_RULES)
# Visible, non-icon text-bearing controls and leaf labels; clipped intentional ellipsis is REVIEW.
MEASURE = """() => {
 const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&r.bottom>0&&r.right>0&&r.top<innerHeight&&r.left<innerWidth&&s.visibility==='visible'&&s.display!=='none'};
 const name=e=>e.tagName.toLowerCase()+(e.id?'#'+e.id:'')+(typeof e.className==='string'&&e.className?'.'+e.className.trim().split(/\\s+/).slice(0,3).join('.'):'');
 const text=e=>(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,100);
 const clipped=[],tiny=[],motion=[],targets=[],controls=[],selects=[]; const canvas=document.createElement("canvas").getContext("2d");
 for(const e of document.querySelectorAll('button,a[href],input,select,textarea,[role=button],[role=switch],label,h1,h2,h3,p,span,small')){
  if(!visible(e))continue;
  const s=getComputedStyle(e),r=e.getBoundingClientRect(),label=text(e);
  const control=e.matches('button,a[href],input,select,textarea,[role=button],[role=switch]');
  if(e.matches('select')&&e.options.length&&!e.multiple&&e.size<=1){
   canvas.font=s.font||[s.fontStyle,s.fontWeight,s.fontSize,s.fontFamily].join(' ');
   const px=v=>parseFloat(v)||0;
   const arrow=s.appearance==='none'?0:Math.max(18,px(s.fontSize)*1.25);
   const usable=e.clientWidth-px(s.paddingLeft)-px(s.paddingRight)-arrow;
   const width=t=>canvas.measureText(t).width+Math.max(0,px(s.letterSpacing))*(t.length-1);
   const selected=e.selectedOptions[0]?.textContent?.trim()||'';
   const longest=Array.from(e.options).map(o=>o.textContent.trim()).sort((a,b)=>width(b)-width(a))[0]||'';
   selects.push({element:name(e),selected,longest,usable:Math.round(usable),selectedWidth:Math.round(width(selected)),longestWidth:Math.round(width(longest)),maxWidth:s.maxWidth,clipped:width(selected)>usable+3,potential:width(longest)>usable+3});
  }
  if(label&&e.children.length===0&&parseFloat(s.fontSize)<12)tiny.push({element:name(e),label,size:s.fontSize});
  if(label&&e.children.length===0&&e.clientWidth>0&&((e.scrollWidth-e.clientWidth>2&&['hidden','clip'].includes(s.overflowX))||(e.scrollHeight-e.clientHeight>2&&['hidden','clip'].includes(s.overflowY))))clipped.push({element:name(e),label,delta:[e.scrollWidth-e.clientWidth,e.scrollHeight-e.clientHeight],ellipsis:s.textOverflow==='ellipsis'});
  if(!control||e.disabled)continue;
  controls.push({element:name(e),label,rect:[r.x,r.y,r.width,r.height]});
  if(r.width<44||r.height<44)targets.push({element:name(e),label,size:[Math.round(r.width),Math.round(r.height)]});
  const props=s.transitionProperty.split(',').map(x=>x.trim()),dur=s.transitionDuration.split(',').map(x=>parseFloat(x)*(x.trim().endsWith('ms')?1:1000));
  const active=props.map((p,i)=>({property:p,ms:dur[i%dur.length]})).filter(x=>x.ms>0);
  const bad=active.filter(x=>x.property==='all'||['width','height','margin','padding','top','left'].includes(x.property)||x.ms>300);
  if(bad.length)motion.push({element:name(e),label,transitions:bad});
 }
 return {selects:selects.slice(0,80),clipped:clipped.slice(0,80),tiny:tiny.slice(0,80),targets:targets.slice(0,80),motion:motion.slice(0,80),controls:controls.slice(0,120),reduced:matchMedia('(prefers-reduced-motion: reduce)').matches};
}"""


STATE = """e => {
 const r=e.getBoundingClientRect();
 const styles=p=>{const s=getComputedStyle(e,p);return {transform:s.transform,background:s.backgroundColor,boxShadow:s.boxShadow,filter:s.filter,opacity:s.opacity,outlineStyle:s.outlineStyle,outlineWidth:s.outlineWidth,outlineColor:s.outlineColor,transitionProperty:s.transitionProperty,transitionDuration:s.transitionDuration,animationName:s.animationName,animationDuration:s.animationDuration}};
 return {rect:[r.x,r.y,r.width,r.height],focusVisible:e.matches(':focus-visible'),self:styles(null),before:styles('::before'),after:styles('::after')};
}"""

def interaction_probe(page, scope, selector, evidence, mobile):
    """Only invoked for explicitly opted-in, isolated local fixtures. Never click."""
    rows=[]; measurements=[]
    if mobile:
        return rows,measurements
    targets=page.locator(selector)
    for i in range(min(targets.count(),4)):
        loc=targets.nth(i)
        if not loc.is_visible() or loc.is_disabled():continue
        box=loc.bounding_box()
        if not box or box["x"]<0 or box["y"]<0 or box["x"]+box["width"]>page.viewport_size["width"] or box["y"]+box["height"]>page.viewport_size["height"]:continue
        before=loc.evaluate(STATE)
        entry={"selector":selector,"index":i,"before":before}
        try:
            # Keyboard modality followed by focus; this probes the visual ring,
            # not keyboard traversal of all controls.
            page.keyboard.press("Tab")
            loc.focus()
            entry["focus"]=loc.evaluate(STATE)
            loc.evaluate("e=>e.blur()")
            loc.hover(timeout=2000)
            entry["hover"]=loc.evaluate(STATE)
            page.mouse.down()
            try:
                entry["pressed"]=loc.evaluate(STATE)
            finally:
                # Release outside the button so no click action is invoked.
                page.mouse.move(0,0)
                page.mouse.up()
            page.emulate_media(reduced_motion="reduce")
            entry["reduced"]=loc.evaluate(STATE)
            loc.hover(timeout=2000)
            entry["reduced_hover"]=loc.evaluate(STATE)
            page.mouse.move(0,0)
        except Exception as error:
            entry["error"]=type(error).__name__
        finally:
            page.emulate_media(reduced_motion="no-preference")
        measurements.append(entry)
    valid=[e for e in measurements if "error" not in e and "pressed" in e]
    if not valid:
        return rows,measurements
    delta=lambda a,b:max(abs(x-y) for x,y in zip(a["rect"],b["rect"]))
    paint=lambda s:tuple(s[p][k] for p in ("self","before","after") for k in ("transform","background","boxShadow","filter","opacity"))
    changed=sum(paint(e["pressed"])!=paint(e["hover"]) for e in valid)
    movement=max(max(delta(e["before"],e["hover"]),delta(e["hover"],e["pressed"])) for e in valid)
    rows.append(result("DESIGN.PRESS","REVIEW",f"Immediate press-state style changed on {changed}/{len(valid)} controls; geometry delta {movement:.2f}px. Continuous gesture behavior not certified.",evidence,scope,"advisory"))
    rings=sum(e["focus"]["focusVisible"] and (e["focus"]["self"]["outlineStyle"] not in ("none","hidden") or e["focus"]["self"]["boxShadow"]!=e["before"]["self"]["boxShadow"]) for e in valid)
    rows.append(result("DESIGN.FOCUS","PASS" if rings==len(valid) else "REVIEW",f"Visible focus indicators measured on {rings}/{len(valid)} sampled controls; full tab order remains untested.",evidence,scope,"advisory"))
    def moving_transitions(s):
        props=[x.strip() for x in s["transitionProperty"].split(",")]
        durations=[x.strip() for x in s["transitionDuration"].split(",")]
        for i,p in enumerate(props):
            if p not in ("all","transform","translate","scale","rotate","width","height","top","left","margin","padding"):continue
            val=durations[i%len(durations)]
            try:ms=float(val[:-2]) if val.endswith("ms") else float(val[:-1])*1000
            except ValueError:continue
            if ms>16:return True
        return s["animationName"]!="none" and any(v.strip() not in ("0s","0ms") for v in s["animationDuration"].split(","))
    reduced_bad=sum(any(moving_transitions(e["reduced_hover"][part]) for part in ("self","before","after")) or delta(e["reduced"],e["reduced_hover"])>1 for e in valid)
    rows.append(result("DESIGN.REDUCED","REVIEW" if reduced_bad else "PASS",f"Reduced-motion moving-transition/geometry proxy: {reduced_bad}/{len(valid)} sampled controls need review. Physical/compositor behavior not tested.",evidence,scope,"advisory"))
    return rows,measurements

def capture_design(page, scope, out, stem, mobile, cfg, allow_interactions=False):
    d=page.evaluate(MEASURE)
    ref=f"design-{stem}.json"
    (out/ref).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
    evidence=f"screen-{stem}.png | {ref}"
    rows=[]
    for rule,key,label in (("DESIGN.CLIP","clipped","potentially clipped leaf labels"),("DESIGN.TYPE","tiny","leaf labels below 12px"),("DESIGN.MOTION","motion","controls with broad, layout or slow transitions")):
        values=d[key]
        rows.append(result(rule,"REVIEW" if values else "PASS",f"{len(values)} {label}; {', '.join(x['element'] for x in values[:5])}",evidence,scope,"advisory"))
    selects=d["selects"]
    clipped=[x for x in selects if x["clipped"]]
    potential=[x for x in selects if x["potential"]]
    rows.append(result("DESIGN.SELECT.CLIP","REVIEW" if clipped or potential else "PASS" if selects else "N/A",f"{len(clipped)} selected values and {len(potential)} longest choices may exceed text area (native arrow allowance); {len(selects)} selects inspected. "+", ".join(x["element"]+" ("+x["selected"]+")" for x in clipped[:4]),evidence,scope,"advisory"))
    if mobile:
        rows.append(result("DESIGN.TARGETS","REVIEW" if d["targets"] else "PASS",f"{len(d['targets'])} measured controls below 44px in either dimension",evidence,scope,"advisory"))
    if allow_interactions and cfg.get("interaction_selector"):
        interaction_rows,probes=interaction_probe(page,scope,cfg["interaction_selector"],evidence,mobile)
        rows.extend(interaction_rows)
        d["interaction_probes"]=probes
        (out/ref).write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
    measured={r["id"] for r in rows}
    for rule in ("DESIGN.HIERARCHY","DESIGN.COHERENCE","DESIGN.TASTE","DESIGN.REFERENCE","DESIGN.PRESS","DESIGN.FOCUS","DESIGN.REDUCED","DESIGN.SHAPE"):
        if rule in measured:continue
        rows.append(result(rule,"NOT TESTED",CRITERIA[rule][1]+" Expert/interaction verification required.",evidence,scope,"advisory"))
    # Project-specific geometric comparisons are configurable and read-only.
    for spec in cfg.get("geometry_checks",[]):
        selector=spec["selector"]
        loc=page.locator(selector)
        sizes=loc.evaluate_all("(els)=>els.map(e=>{let r=e.getBoundingClientRect();return [r.width,r.height,r.x,r.y]}).filter(r=>r[0]>0&&r[1]>0)")
        if not sizes:continue
        kind=spec["kind"];tol=float(spec.get("tolerance",2))
        if kind=="square": delta=max(abs(x[0]-x[1]) for x in sizes)
        elif kind=="equal-size":delta=max(max(x[i] for x in sizes)-min(x[i] for x in sizes) for i in (0,1))
        else: raise ValueError("Unsupported geometry check")
        rule=spec["id"]
        rows.append(result(rule,"FAIL" if delta>tol else "PASS",f"{selector}: {kind}, maximum delta {delta:.1f}px (tolerance {tol:g}px), measured {len(sizes)} elements",evidence,scope,"advisory"))
    return rows

# Each package is accounted for. A scoped proxy is not a full application of the skill.
MAPPING={
 "apple-design":["DESIGN.PRESS","DESIGN.FOCUS","DESIGN.REDUCED"],
 "impeccable":["DESIGN.HIERARCHY","DESIGN.TYPE","DESIGN.CLIP"],
 "ui-ux-pro-max":["DESIGN.COHERENCE","DESIGN.TYPE","DESIGN.TARGETS","A11Y.AXE"],
 "better-design":["DESIGN.SHAPE","DESIGN.CLIP","DESIGN.TASTE","DESIGN.TOKENS"],
 "emil-design-eng":["DESIGN.HIERARCHY","DESIGN.PRESS","DESIGN.MOTION"],
 "review-animations":["DESIGN.MOTION","DESIGN.PRESS","DESIGN.REDUCED"],
 "animation-performance":["DESIGN.MOTION","WEB.MOTION"],
 "mobile-native":["DESIGN.TARGETS","MOB-002","WEB.INPUTS","WEB.DEVICE"],
 "break-ui":["UX.STRESS","DESIGN.CLIP"],
 "fix-layout-shift":["WEB.CLS"],
 "learn-taste":["DESIGN.TASTE"],
 "gestures":["WEB.GESTURES"],
 "cue-design":["DESIGN.REFERENCE"],
 "animate":["DESIGN.MOTION","DESIGN.REDUCED"],
 "choreograph":["DESIGN.MOTION","DESIGN.PRESS"],
 "improve-animations":["DESIGN.MOTION","DESIGN.PRESS"],
 "remove-animations":["DESIGN.MOTION"],
 "find-animation-opportunities":["DESIGN.PRESS"],
}
def build_checklists(doc):
    by=defaultdict(list)
    for row in doc["checks"]:by[row["id"]].append(row)
    packages=[]
    related={entry['name']:entry for entry in skill_matrix()}
    for source in sources():
        if source["id"]=="cue-design": names=["cue-design"]
        elif source.get("installable"):
            names=list(dict.fromkeys(x for group in source.get("profiles",{}).values() for x in group))
        else:continue
        for name in names:
            coverage=related.get(name,{})
            # Keep task-specific reference tools out of automatic certification.
            rules=list(dict.fromkeys(MAPPING.get(name,[])+coverage.get('related_checks',[])+coverage.get('review_checks',[]))) if name in MAPPING else coverage.get('related_checks',[])
            if doc.get('platform') and source.get('installable') and name not in source.get('profiles',{}).get(doc['platform'],[]): rules=[]
            matches=[r for rule in rules for r in by.get(rule,[])]
            counts=Counter(r["status"] for r in matches)
            if not rules:
                status="N/A"
                reason="Task-specific tool; not automatically applicable to a read-only screen audit."
            elif not matches or not any(r["status"] in ("PASS","REVIEW","FAIL") for r in matches):
                status="NOT TESTED";reason="Applicable guidance, but no executed check evidence."
            else:
                status="PARTIAL";reason="Scoped automated/observed checks; remaining expert criteria require explicit review."
            packages.append(dict(skill=name,source=source["id"],revision=source.get("revision"),url=source["url"],status=status,reason=reason,rules=rules,counts=dict(counts),related_checks=coverage.get('related_checks',[]),review_checks=coverage.get('review_checks',[]),scope=coverage.get('scope','Reference-only guidance; expert judgment required.')))
    checks=[]
    improvements=[]
    for rule,rows in by.items():
        if not rows:continue
        counts=Counter(r["status"] for r in rows)
        sample=rows[0]
        source,action=CRITERIA.get(rule,(sample.get("rule",{}).get("source","project"),sample.get("rule",{}).get("remediation","Review the measured finding and repeat the same check.")))
        checks.append(dict(id=rule,source=source,counts=dict(counts),scopes=len(set(r["scope"] for r in rows)),criterion=action))
        outstanding=[r for r in rows if r["status"] in ("FAIL","REVIEW","NOT TESTED")]
        if not outstanding:continue
        # Aggregate identical findings but keep individual scope and evidence references.
        improvements.append(dict(id=rule,source=source,action=action,priority="high" if counts["FAIL"] else "review" if counts["REVIEW"] else "coverage",status="OPEN",findings=[dict(scope=r["scope"],status=r["status"],message=r["message"],evidence=r["evidence"]) for r in outstanding],retest="Re-run identical rule and scope; require evidence and explicit approval for subjective design."))
    improvements.sort(key=lambda x:({"high":0,"review":1,"coverage":2}[x["priority"]],x["id"]))
    expert_ids=("DESIGN.HIERARCHY","DESIGN.COHERENCE","DESIGN.TASTE","DESIGN.REFERENCE","DESIGN.PRESS")
    return dict(schemaVersion=1,commit=doc["commit"],technical_verdict=doc["verdict"],design_verdict="REVIEW REQUIRED",skills=packages,checks=checks,improvements=improvements,expert_required=list(expert_ids))
