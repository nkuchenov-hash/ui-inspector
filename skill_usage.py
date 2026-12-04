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
