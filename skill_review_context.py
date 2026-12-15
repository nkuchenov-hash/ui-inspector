"""Build a screen-review packet from actual pinned Skill documents.

No upstream scripts or prompts are executed. Skill prose is reference data,
not authority to perform actions. A visual provider is deliberately read-only.
"""
import hashlib
import json
from pathlib import Path
from rule_registry import sources
from design_review import CRITERIA

# Review-specific documents; specialized construction skills remain explicitly scoped.
CORE=("apple-design","emil-design-eng","review-animations","mobile-native",
      "break-ui","learn-taste","impeccable","ui-ux-pro-max","better-design")
ADDITIONAL={
 "review-animations":["STANDARDS.md"],
 "impeccable":["reference/critique-rubric.md","reference/craft-floor.md"],
 "ui-ux-pro-max":["references/quick-reference.md","references/pro-rules.md"],
 "better-design":["references/design-md.md"],
}

def source_packet(checkouts, report=None):
    """checkouts contains source-id / pinned-revision trees from trusted CI."""
    docs=[]
    for src in sources():
        if not src.get("installable"):continue
        names=set(x for group in src.get("profiles",{}).values() for x in group)
        for skill in CORE:
            if skill not in names:continue
            base=checkouts/src["id"]/src["skill_path"]/skill
            for relative in ["SKILL.md",*ADDITIONAL.get(skill,[])]:
                file=base/relative
                if not file.is_file():
                    docs.append({"skill":skill,"source":src["id"],"revision":src["revision"],"file":relative,"status":"NOT AVAILABLE"})
                    continue
                raw=file.read_bytes()
                if len(raw)>1_000_000:raise ValueError("Skill document exceeds size limit")
                docs.append({"skill":skill,"source":src["id"],"revision":src["revision"],"file":relative,
                             "sha256":hashlib.sha256(raw).hexdigest(),"status":"LOADED","text":raw.decode("utf-8",errors="replace")})
    if report:
        from vibe_catalog import source_documents
        cache=source_documents()
        coverage=report.get("design_review",{}).get("vibe_catalog",{})
        for family in coverage.get("families",[]):
            for unit in family["skills"]:
                if not unit["applicable"] or unit.get("phase")=="process":continue
                for ref in unit["sources"]:
                    src=cache.get((family["id"],family["revision"],ref["path"]),{})
                    docs.append({"skill":family["id"]+"/"+unit["name"],"source":family["id"],"revision":family["revision"],"file":ref["path"],"status":src.get("status","NOT AVAILABLE"),"sha256":src.get("sha256"),"text":src.get("text",""),"priority":unit.get("priority",3)})
    return docs

def compact_context(docs, scope, measurements, project_context="", max_chars=36000):
    """Select exact relevant passages from the pinned documents; retain provenance."""
    loaded=[d for d in docs if d["status"]=="LOADED"]
    terms=("hierarchy","typography","contrast","spacing","density","layout","alignment",
           "touch","motion","feedback","focus","interrupt","reduced-motion","hover","reference","consistency")
    cap=max(250,min(3500,max_chars//max(1,len(loaded))))
    excerpts=[]
    for d in loaded:
        parts=d["text"].split("\n\n")
        scored=sorted(enumerate(parts),key=lambda p:(-sum(t in p[1].lower() for t in terms),p[0]))
        selected=[];remaining=cap
        for _,paragraph in scored:
            if remaining<=0:break
            if len(paragraph.strip())<30:continue
            selected.append(paragraph[:remaining])
            remaining-=len(selected[-1])+2
        excerpts.append({"skill":d["skill"],"revision":d["revision"],"file":d["file"],"sha256":d["sha256"],"passages":"\n\n".join(selected)})
    return {"scope":scope,"project_constraints":project_context[:8000],
            "measurements":measurements,"criteria":{k:{"source":v[0],"criterion":v[1]} for k,v in CRITERIA.items()},
            "sources":excerpts,"missing_sources":[{k:v for k,v in d.items() if k!="text"} for d in docs if d["status"]!="LOADED"]}

def save_manifest(directory,docs):
    manifest=[{k:v for k,v in d.items() if k!="text"} for d in docs]
    (directory/"review-sources.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    return manifest
