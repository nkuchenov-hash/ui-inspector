"""Private, explicitly requested local-provider AI review persistence."""
import datetime
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from ai_review import SCREEN, checked_picture, endpoint_url, review

RUN = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{8}")
PROJECT = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")

def provider_config():
    endpoint=os.getenv("UI_INSPECTOR_REVIEW_ENDPOINT","").strip()
    model=os.getenv("UI_INSPECTOR_REVIEW_MODEL","").strip()
    if not endpoint or not model or len(model)>200:return None
    try:endpoint_url(endpoint,False)
    except ValueError:return None
    return {"endpoint":endpoint,"model":model,"key":os.getenv("UI_INSPECTOR_REVIEW_KEY")}

def report_directory(home,project,run):
    if not PROJECT.fullmatch(project) or not RUN.fullmatch(run):
        raise ValueError("Invalid project or audit identifier")
    root=(home/"reports").resolve(); path=(root/project/run).resolve()
    if not path.is_relative_to(root) or not (path/"report.json").is_file():
        raise ValueError("Audit not found")
    return path

def review_path(directory,screenshot):
    if not SCREEN.fullmatch(screenshot):raise ValueError("Invalid capture")
    return directory/("ai-review-"+screenshot.removeprefix("screen-").removesuffix(".png")+".json")

def store_review(directory,screenshot,config,context=None):
    picture,scope,commit=checked_picture(directory,screenshot)
    doc=review(directory,screenshot,config["endpoint"],config["model"],config.get("key"),context=context,allow_remote=False)
    doc["timestamp"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
    doc["screenshot_sha256"]=hashlib.sha256(picture).hexdigest()
    destination=review_path(directory,screenshot)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=directory,delete=False) as f:
        json.dump(doc,f,ensure_ascii=False,indent=2);tmp=Path(f.name)
    try:tmp.replace(destination)
    finally:
        if tmp.exists():tmp.unlink()
    return doc

def read_review(directory,screenshot):
    p=review_path(directory,screenshot)
    if not p.is_file() or p.is_symlink():return None
    try:
        picture,_,commit=checked_picture(directory,screenshot)
        data=json.loads(p.read_text(encoding="utf-8"))
        if data.get("commit")!=commit or data.get("screenshot_sha256")!=hashlib.sha256(picture).hexdigest():return None
        return data
    except (OSError,ValueError,TypeError,KeyError):return None
