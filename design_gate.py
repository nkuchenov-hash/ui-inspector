"""Independent paired design decision, not a count of CSS checks.

A candidate can be published as evidence but cannot be recommended without
complete paired review. Human rejection is authoritative for the reviewed scope.
"""
import hashlib,json,re
from pathlib import Path
from collections import Counter

DIMENSIONS=("composition","hierarchy","legibility","spacing","component_craft","identity","interaction")
VALUES={"BETTER","EQUAL","WORSE","UNREVIEWED"}
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def pairs(before,after):
    a={r["scope"]:r for r in before["captures"]};b={r["scope"]:r for r in after["captures"]}
    return [(s,a.get(s),b.get(s)) for s in sorted(a.keys()|b.keys())]
def evaluate(before,after,old_dir,new_dir,reviews=(),*,required=None):
    old_dir,new_dir=Path(old_dir),Path(new_dir)
    required=set(required) if required is not None else set(s for s,_,_ in pairs(before,after))
    records={};errors=[]
    for r in reviews:
        scope=r.get("scope")
        if scope in records:raise ValueError("Duplicate paired decision")
        records[scope]=r
    decisions=[]
    for scope,a,b in pairs(before,after):
        r=records.get(scope);valid=False
        if a and b and r:
            try:
                for shot in (a,b):
                    if not re.fullmatch(r"screen-\d+-\d+(?:-[a-z-]+)?\.png",shot["file"]):raise ValueError("Invalid capture")
                valid=(r["before_sha256"]==digest(old_dir/a["file"]) and r["after_sha256"]==digest(new_dir/b["file"])
                       and r["before_commit"]==before["commit"] and r["after_commit"]==after["commit"]
                       and set(r["dimensions"])==set(DIMENSIONS) and all(v in VALUES for v in r["dimensions"].values())
                       and bool(r["reviewer"].strip()) and bool(r["reason"].strip()))
            except (OSError,ValueError,KeyError,TypeError,AttributeError):valid=False
            if not valid:errors.append(scope)
        dims=r["dimensions"] if valid else dict.fromkeys(DIMENSIONS,"UNREVIEWED")
        # A specific regression cannot be cancelled by improvements elsewhere.
        state="REJECTED" if "WORSE" in dims.values() else "PENDING" if "UNREVIEWED" in dims.values() else "IMPROVED" if "BETTER" in dims.values() else "EQUAL"
        decisions.append(dict(scope=scope,before=a,after=b,required=scope in required,dimensions=dims,state=state,
                              reviewer=r["reviewer"] if valid else None,reason=r["reason"] if valid else "Independent paired review missing or invalid"))
    counts=Counter(r["state"] for r in decisions)
    seen={r["scope"] for r in decisions if r["required"]}
    # A rejected optional scope also prevents promotion.
    verdict="REJECTED" if counts["REJECTED"] else "PENDING" if required-seen or any(r["required"] and r["state"]=="PENDING" for r in decisions) or errors else "NO IMPROVEMENT" if not counts["IMPROVED"] else "ELIGIBLE FOR OWNER REVIEW"
    return dict(schemaVersion=1,before=before["commit"],after=after["commit"],verdict=verdict,counts=dict(counts),decisions=decisions,invalid_reviews=errors,
                note="Visual decision only; technical gate, native interaction coverage and owner acceptance remain separate.")
