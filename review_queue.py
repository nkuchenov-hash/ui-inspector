"""Merge visual findings into the canonical improvement checklist, preserving provenance.

Structured expert suggestions are advisory until a reviewer confirms them.
Compact-model observations are a separate validation task, not defects.
"""
import hashlib
from collections import Counter

def finding_id(commit,scope,criterion,location):
    return "UX-"+hashlib.sha256("\0".join((commit,scope,criterion,location)).encode()).hexdigest()[:16]

def integrate(report,expert):
    if expert.get("commit") not in (None,report.get("commit")):raise ValueError("Expert review belongs to a different revision")
    d=report["design_review"]
    captures={r["scope"]:r["evidence"] for r in report["checks"] if r["id"]=="WEB.HTTP" and r["status"]=="PASS"}
    sources={x["skill"] for x in expert.get("sources",[]) if x.get("status")=="LOADED"}
    # Rebuild idempotently; keep objective findings untouched.
    improvements=[i for i in d["improvements"] if i.get("origin")!="visual-review"]
    coverage=Counter()
    for screen in expert.get("screens",[]):
        scope=screen["scope"]
        capture=screen["capture"]
        if captures.get(scope)!=capture:raise ValueError("Expert screen not bound to the audit capture")
        checked=screen.get("checked",[]) if screen.get("status")=="REVIEW" else []
        coverage.update(checked)
        for f in screen.get("findings",[]) if checked else []:
            criterion=f["criterion"]
            if criterion not in checked:raise ValueError("Finding without criterion coverage")
            from design_review import CRITERIA
            source,rule=CRITERIA[criterion]
            item_id=finding_id(report["commit"],scope,criterion,f["location"])
            improvements.append({"id":item_id,"origin":"visual-review","criterion_id":criterion,
                                 "source":source,"source_loaded":source in sources,
                                 "action":f["after"],"priority":"review","status":"AWAITING VALIDATION",
                                 "severity":f["severity"],"location":f["location"],"before":f["before"],"why":f["why"],
                                 "findings":[{"scope":scope,"status":"REVIEW","message":f["location"]+": "+f["before"]+" — "+f["why"],"evidence":capture}],
                                 "retest":"Inspect matching screen and component after an approved fix. Require before/after visual evidence and reviewer confirmation."})
        cpu=screen.get("cpu_observation",{})
        if cpu.get("status")=="REVIEW":
            for i,observation in enumerate(cpu.get("checks",[])):
                improvements.append({"id":finding_id(report["commit"],scope,"CPU",str(i)),"origin":"visual-review",
                                     "source":"compact local model","action":"Validate the observation against the screenshot and pinned criteria before proposing a change.",
                                     "priority":"coverage","status":"AWAITING VALIDATION",
                                     "findings":[{"scope":scope,"status":"REVIEW","message":observation["message"],"evidence":capture}],
                                     "retest":"Confirm or reject the observation; do not generate a fix solely from this model output."})
    d["improvements"]=sorted(improvements,key=lambda x:({"high":0,"review":1,"coverage":2}[x["priority"]],x["id"]))
    d["visual_coverage"]={"reviewed":expert.get("reviewed",0),"total":expert.get("total",0),"cpu_reviewed":expert.get("cpu_reviewed",0),"criteria":dict(coverage),"loaded_skills":sorted(sources),"unreviewed":max(0,expert.get("total",0)-expert.get("reviewed",0))}
    d["design_verdict"]="REVIEW REQUIRED"
    return report
