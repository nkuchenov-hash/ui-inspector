"""Plan and explicitly install reviewed local skill packages without executing them."""
import argparse, hashlib, json, re, shutil, tempfile
from pathlib import Path
from inspector import detect, inside, DEFAULTS

def digest_tree(path):
    if path.is_symlink() or not path.is_dir(): raise ValueError("Skill must be a real directory")
    h=hashlib.sha256()
    files=sorted(path.rglob("*"))
    for f in files:
        if f.is_symlink(): raise ValueError("Symlinks not allowed in skills")
        if f.is_file():
            b=f.read_bytes(); name=f.relative_to(path).as_posix().encode()
            h.update(len(name).to_bytes(8,"big")+name+len(b).to_bytes(8,"big")+b)
        elif not f.is_dir(): raise ValueError("Special files not allowed")
    if not (path/"SKILL.md").is_file(): raise ValueError("SKILL.md missing")
    return h.hexdigest()

def plan(root,source,cfg):
    profile=cfg.get("platform",detect(root))
    if profile not in DEFAULTS: raise ValueError("Unknown platform profile")
    names=cfg.get("required_skills",DEFAULTS[profile])
    results=[]
    for name in dict.fromkeys(names):
        if not re.fullmatch(r"[a-zA-Z0-9_-]+",name): raise ValueError("Invalid skill name")
        src=inside(source,name); dest=inside(root,f".agents/skills/{name}")
        # Reject redirected package directories even when they resolve inside the root.
        if (source/name).is_symlink() or (root/f".agents/skills/{name}").is_symlink(): raise ValueError("Symlink package")
        row={"name":name,"source":str(src),"destination":str(dest),"status":"SOURCE MISSING","source_digest":None,"installed_digest":None}
        if src.is_dir():
            row["source_digest"]=digest_tree(src)
            row["status"]="INSTALL AVAILABLE"
        if dest.exists():
            row["installed_digest"]=digest_tree(dest)
            row["status"]="CURRENT" if row["source_digest"]==row["installed_digest"] else "DIFFERS — REVIEW" if row["source_digest"] else "INSTALLED — SOURCE UNAVAILABLE"
        results.append(row)
    return {"platform":profile,"skills":results,"note":"Recommendations use local reviewed source packages; no code or instructions executed."}

def apply(root,source,cfg,approved):
    doc=plan(root,source,cfg)
    eligible=[r for r in doc["skills"] if r["status"]=="INSTALL AVAILABLE"]
    if any(approved.get(r["name"])!=r["source_digest"] for r in eligible): raise ValueError("Every new package needs an explicit approved tree hash")
    for row in eligible:
        dest=Path(row["destination"]);src=Path(row["source"])
        dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.exists(): raise ValueError("Will not overwrite existing skill")
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage=Path(tmp)/"package";shutil.copytree(src,stage,symlinks=True)
            if digest_tree(stage)!=row["source_digest"]: raise ValueError("Package changed during copying")
            if dest.exists(): raise ValueError("Will not overwrite existing skill")
            stage.rename(dest)
    return plan(root,source,cfg)


def update(root, source, cfg, name, approved):
    rows = {row["name"]: row for row in plan(root, source, cfg)["skills"]}
    row = rows.get(name)
    if not row or row["status"] != "DIFFERS — REVIEW":
        raise ValueError("Select an installed skill with a differing reviewed version")
    old, new = row["installed_digest"], row["source_digest"]
    if approved.get(name) != {"installed": old, "replacement": new}:
        raise ValueError("An update requires approval of the installed and replacement tree hashes")
    dest = Path(row["destination"])
    recovery = dest.parent / f".{name}.update-recovery"
    recovery.mkdir()
    backup = recovery / "previous"
    staging = recovery / "next"
    try:
        shutil.copytree(Path(row["source"]), staging, symlinks=True)
        if digest_tree(staging) != new or digest_tree(dest) != old:
            raise ValueError("Package changed during copying")
        dest.rename(backup)
        try:
            staging.rename(dest)
        except OSError:
            if not dest.exists():
                backup.rename(dest)
            raise
    finally:
        if backup.exists() and not dest.exists():
            backup.rename(dest)
        if not backup.exists() or (dest.exists() and digest_tree(dest) == new):
            shutil.rmtree(recovery)
    return plan(root, source, cfg)

def main():
    p=argparse.ArgumentParser();p.add_argument("project",type=Path);p.add_argument("--source",type=Path,required=True,help="Local directory containing reviewed skill folders")
    operation = p.add_mutually_exclusive_group()
    operation.add_argument("--apply",action="store_true")
    operation.add_argument("--update",metavar="SKILL")
    p.add_argument("--approved",type=Path,help="JSON map of approved package hashes")
    a=p.parse_args();root=a.project.resolve();source=a.source.resolve()
    if not root.is_dir() or not source.is_dir():p.error("Project and source directories must exist")
    c=root/"ui-inspector.json";cfg=json.loads(c.read_text()) if c.is_file() else {}
    if (a.apply or a.update) and not a.approved:
        p.error("--apply and --update require --approved")
    if a.update:
        doc = update(root,source,cfg,a.update,json.loads(a.approved.read_text(encoding="utf-8")))
    elif a.apply:
        doc = apply(root,source,cfg,json.loads(a.approved.read_text(encoding="utf-8")))
    else:
        doc = plan(root,source,cfg)
    print(json.dumps(doc,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
