"""Read-only evidence from an explicitly selected existing Appium session."""
import base64
import datetime
import io
import ipaddress
import json
import math
import re
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler, Request, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree
from PIL import Image
from audit_results import result

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def session_url(endpoint,session):
    u=urlsplit(endpoint)
    try:local=ipaddress.ip_address(u.hostname or "").is_loopback
    except ValueError:local=False
    if not local or u.scheme not in ("http","https") or u.username or u.password or u.query or u.fragment:
        raise ValueError("Appium must be an explicit HTTP(S) loopback IP endpoint")
    if not re.fullmatch(r"/[A-Za-z0-9_/-]*",u.path or "/") or "//" in u.path:
        raise ValueError("Invalid Appium base path")
    if not isinstance(session,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",session):
        raise ValueError("Invalid existing Appium session ID")
    return endpoint.rstrip("/")+"/session/"+session

def get(url,limit=2_000_000):
    opener=build_opener(ProxyHandler({}),NoRedirect())
    with opener.open(Request(url,method="GET",headers={"Accept":"application/json"}),timeout=15) as response:
        raw=response.read(limit+1)
    if len(raw)>limit:raise ValueError("Appium response exceeded evidence limit")
    doc=json.loads(raw)
    if not isinstance(doc,dict) or "value" not in doc:raise ValueError("Unexpected WebDriver response")
    return doc["value"]

def current_context(base):
    try:return get(base+"/appium/context")
    except HTTPError as error:
        if error.code not in (404,405,501):raise
        return get(base+"/context")

def snapshot(endpoint,session,out,include_hierarchy=False):
    base=session_url(endpoint,session);out.mkdir(parents=True,exist_ok=True)
    scope="native session snapshot"
    metadata={"timestamp":datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "note":"Read-only sequential capture from an existing session; device type and build identity are not independently verified."}
    rows=[]
    def record():
        (out/"native-metadata.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding="utf-8")
    try:
        context=current_context(base)
        metadata["context"]=context if isinstance(context,str) else "unknown"
        if context!="NATIVE_APP":
            record()
            return [result("NATIVE.CAPTURE","NOT TESTED","The active context is not confirmed as NATIVE_APP.","native-metadata.json",scope),
                    result("RUNTIME","NOT TESTED","Native behavior and device coverage are untested.",scope=scope)]
        try:
            caps=get(base+"/appium/capabilities")
            caps=caps.get("capabilities",{}) if isinstance(caps,dict) else {}
            if not isinstance(caps,dict):caps={}
            metadata["reported_capabilities"]={k:caps[k] for k in ("platformName","platformVersion","appium:platformVersion","automationName","appium:automationName") if isinstance(caps.get(k),str)}
        except (HTTPError,URLError,TimeoutError,ValueError,TypeError):
            metadata["reported_capabilities"]={}
        try:
            rect=get(base+"/window/rect")
            if not isinstance(rect,dict) or any(type(rect.get(k)) not in (int,float) or not math.isfinite(rect[k]) for k in ("x","y","width","height")) or not 0<rect["width"]<=20000 or not 0<rect["height"]<=20000:
                raise ValueError("Invalid window geometry")
            metadata["window_rect"]={k:rect[k] for k in ("x","y","width","height")}
            rows.append(result("NATIVE.WINDOW","PASS","Driver reported window geometry.","native-metadata.json",scope,"advisory"))
        except (HTTPError,URLError,TimeoutError,ValueError,TypeError):
            rows.append(result("NATIVE.WINDOW","NOT TESTED","Driver did not provide usable window geometry.",scope=scope,severity="advisory"))
        image=base64.b64decode(get(base+"/screenshot",limit=16_000_000),validate=True)
        if len(image)>10_000_000:raise ValueError("PNG exceeds evidence limit")
        with Image.open(io.BytesIO(image)) as im:
            if im.format!="PNG" or im.width*im.height>40_000_000:raise ValueError("Invalid PNG capture")
            metadata["image_pixels"]={"width":im.width,"height":im.height};im.verify()
        if current_context(base)!="NATIVE_APP":raise ValueError("Context changed during capture")
        (out/"native-screen.png").write_bytes(image)
        rows.append(result("NATIVE.CAPTURE","PASS","PNG obtained from an existing NATIVE_APP context.","native-screen.png | native-metadata.json",scope))
        if include_hierarchy:
            try:
                xml=get(base+"/source",limit=3_000_000)
                if not isinstance(xml,str) or re.search(r"<!\s*(DOCTYPE|ENTITY)",xml,re.I):raise ValueError("Unsupported hierarchy")
                tree=ElementTree.fromstring(xml)
                if current_context(base)!="NATIVE_APP":raise ValueError("Context changed during hierarchy capture")
                hierarchy={"format":"xml","node_count":sum(1 for _ in tree.iter()),"source":xml}
                (out/"native-hierarchy.json").write_text(json.dumps(hierarchy,ensure_ascii=False),encoding="utf-8")
                rows.append(result("NATIVE.HIERARCHY","PASS","Native XML hierarchy obtained; no semantic accessibility certification.","native-hierarchy.json",scope,"advisory"))
            except (HTTPError,URLError,TimeoutError,ValueError,TypeError,ElementTree.ParseError):
                rows.append(result("NATIVE.HIERARCHY","NOT TESTED","Hierarchy unavailable or invalid.",scope=scope,severity="advisory"))
        else:rows.append(result("NATIVE.HIERARCHY","NOT TESTED","Hierarchy capture was not explicitly requested.",scope=scope,severity="advisory"))
    except (HTTPError,URLError,TimeoutError,ValueError,TypeError,OSError,Image.DecompressionBombError) as exc:
        rows.append(result("NATIVE.CAPTURE","NOT TESTED",f"Native capture unavailable ({type(exc).__name__}).",scope=scope))
    record()
    rows.append(result("NATIVE.DEVICE","NOT TESTED","Physical device vs simulator and exact app build are not independently verified.",scope=scope,severity="advisory"))
    rows.append(result("RUNTIME","NOT TESTED","Snapshot is not a functional, gesture, accessibility, or full native runtime audit.",scope=scope))
    return rows
