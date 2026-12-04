"""Verify declared skill application against the actual checked-out files.

A verified receipt is traceability, not independent proof of an agent's reasoning
or an attested test run. Keep receipts small, explicit, and reviewable.
"""
import hashlib
import json
import re
from pathlib import Path
from audit_results import result

RECEIPT="ui-inspector.skill-usage.json"
NAME=re.compile(r"[a-zA-Z0-9_-]{1,80}")
SHA=re.compile(r"[a-f0-9]{64}")

def digest(root,path):
    if not isinstance(path,str) or not path or len(path)>300 or Path(path).is_absolute():
        raise ValueError("Invalid evidence path")
    candidate=(root/path).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file() or candidate.stat().st_size>5_000_000:
        raise ValueError("Evidence file missing, external or too large")
    if candidate==root/RECEIPT:raise ValueError("Receipt cannot attest itself")
    return hashlib.sha256(candidate.read_bytes()).hexdigest()

def verify(root,required):
    root=root.resolve();path=root/RECEIPT
    if not path.is_file():
        return [result("AI.USAGE","NOT TESTED","No skill application receipt; installed files alone prove nothing.",severity="advisory")]
    try:
        if path.is_symlink() or path.stat().st_size>100_000:raise ValueError("Invalid receipt file")
        doc=json.loads(path.read_text(encoding="utf-8"))
        entries=doc["applications"]
        if doc.get("schemaVersion")!=1 or not isinstance(entries,list) or not 1<=len(entries)<=50:raise ValueError("Invalid receipt schema")
        seen=set();rows=[]
        for entry in entries:
            name=entry["skill"];scope=entry["scope"];decision=entry["decision"];files=entry["files"]
            if not isinstance(name,str) or not NAME.fullmatch(name) or name in seen:raise ValueError("Invalid or duplicate skill")
            seen.add(name)
            if not isinstance(scope,str) or not 1<=len(scope)<=300 or not isinstance(decision,str) or not 1<=len(decision)<=1000:raise ValueError("Missing application decision")
            if not isinstance(files,list) or not 1<=len(files)<=20:raise ValueError("Missing file evidence")
            skill_path=f".agents/skills/{name}/SKILL.md"
            expected=entry["skill_sha256"]
            if not isinstance(expected,str) or not SHA.fullmatch(expected):raise ValueError("Invalid skill hash")
            valid=digest(root,skill_path)==expected
            for file in files:
                p=file["path"];expected=file["sha256"]
                if not isinstance(expected,str) or not SHA.fullmatch(expected):raise ValueError("Invalid evidence hash")
                if p==skill_path:raise ValueError("Application evidence must include a separate file")
                actual=digest(root,p)
                valid=(actual==expected) and valid
            rows.append(result("AI.USAGE","REVIEW" if valid else "FAIL",
                               f"{name}: matching skill and file hashes; human/agent review required" if valid else f"{name}: receipt does not match checked-out files",
                               RECEIPT,scope,"advisory"))
        missing=sorted(set(required)-seen)
        if missing:rows.append(result("AI.USAGE","NOT TESTED","No application receipt for: "+", ".join(missing),severity="advisory"))
        return rows
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
        return [result("AI.USAGE","FAIL",f"Invalid or stale application receipt ({type(e).__name__})",RECEIPT,severity="advisory")]


def record(root,name,scope,decision,files):
    """Record an explicit, author-supplied decision against exact current files."""
    root=root.resolve()
    if not isinstance(name,str) or not NAME.fullmatch(name):raise ValueError("Invalid skill name")
    if not 1<=len(scope)<=300 or not 1<=len(decision)<=1000 or not 1<=len(files)<=20:raise ValueError("Invalid application details")
    skill_path=f".agents/skills/{name}/SKILL.md"
    if skill_path in files:raise ValueError("Use affected files, not only the skill")
    entry={"skill":name,"scope":scope,"decision":decision,"skill_sha256":digest(root,skill_path),
           "files":[{"path":p,"sha256":digest(root,p)} for p in dict.fromkeys(files)]}
    path=root/RECEIPT
    if path.is_symlink():raise ValueError("Receipt symlink prohibited")
    if path.exists():
        if path.stat().st_size>100_000:raise ValueError("Receipt too large")
        doc=json.loads(path.read_text(encoding="utf-8"))
        if doc.get("schemaVersion")!=1 or not isinstance(doc.get("applications"),list):raise ValueError("Invalid existing receipt")
        entries=[r for r in doc["applications"] if r.get("skill")!=name]
    else:entries=[]
    entries.append(entry)
    if len(entries)>50:raise ValueError("Too many receipts")
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(mode="w",dir=root,encoding="utf-8",delete=False) as handle:
        json.dump({"schemaVersion":1,"applications":entries},handle,ensure_ascii=False,indent=2)
        handle.write("\n");tmp=Path(handle.name)
    try:tmp.replace(path)
    finally:
        if tmp.exists():tmp.unlink()
    return entry

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description="Record an explicit skill application, not an automatic attestation")
    parser.add_argument("project",type=Path);parser.add_argument("--skill",required=True)
    parser.add_argument("--scope",required=True);parser.add_argument("--decision",required=True)
    parser.add_argument("--file",required=True,action="append")
    a=parser.parse_args()
    print(json.dumps(record(a.project,a.skill,a.scope,a.decision,a.file),ensure_ascii=False,indent=2))
