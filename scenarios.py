"""Opt-in local browser scenarios. No arbitrary scripts, clicks, or form submission."""
import json
import math
import re
import time
from urllib.parse import urlsplit
from audit_results import result

RULES = {"long-text": "UX.STRESS", "empty-text": "UX.STRESS",
         "touch-scroll": "WEB.GESTURES", "observe-motion": "WEB.MOTION", "large-list": "UX.STRESS", "loading-state": "UX.STRESS", "error-state": "UX.STRESS"}
LOCAL = {"127.0.0.1", "::1", "localhost"}

def validate(config):
    if not isinstance(config, list) or len(config) > 20:
        raise ValueError("scenarios must be a list of up to 20 entries")
    seen=set()
    for s in config:
        if not isinstance(s, dict) or s.get("kind") not in RULES:
            raise ValueError("Unsupported scenario kind")
        name=s.get("id","")
        if not isinstance(name,str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}",name) or name in seen:
            raise ValueError("Scenario IDs must be unique simple names")
        seen.add(name)
        for k in ("selector","route"):
            if not isinstance(s.get(k),str) or not 1<=len(s[k])<=300:
                raise ValueError("Scenario needs a bounded selector and exact route")
        if s["kind"]=="long-text" and (not isinstance(s.get("text"),str) or not 1<=len(s["text"])<=2000):
            raise ValueError("long-text needs an explicit text of 1–2000 characters")
        if s["kind"] in ("loading-state","error-state"):
            request=s.get("request_path")
            if not isinstance(request,str) or not 1<=len(request)<=300 or not request.startswith("/") or request.startswith("//") or "\\" in request or "#" in request or request==s["route"]:raise ValueError("Use a separate same-origin request path")
            ms=s.get("timeout_ms",3000)
            if type(ms) is not int or not 100<=ms<=5000:raise ValueError("Invalid network-state timeout")
        if s["kind"]=="large-list":
            count=s.get("count",50)
            if type(count) is not int or not 2<=count<=200:raise ValueError("Invalid list count")
        if s["kind"]=="observe-motion":
            ms=s.get("duration_ms",800)
            if type(ms) is not int or not 200<=ms<=2000:raise ValueError("Invalid observation duration")
        if s["kind"]=="touch-scroll":
            if s.get("axis","y") not in ("x","y"):raise ValueError("Invalid scroll axis")
            n=s.get("minimum_scroll",30)
            if type(n) is not int or not 1<=n<=300:raise ValueError("Invalid minimum scroll")
    return config

def authorized(base, fixture, enabled):
    return enabled and (fixture is not None or (
        base and urlsplit(base).scheme in ("http","https") and urlsplit(base).hostname in LOCAL
    ))

def evidence(out,stem,scenario,data,page):
    name=f"scenario-{stem}-{scenario['id']}"
    trace=name+".json"; image=name+".png"
    (out/trace).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    page.screenshot(path=str(out/image),animations="disabled",timeout=10000)
    return trace+" | "+image

def text_stress(page,scenario,scope,out,stem):
    loc=page.locator(scenario["selector"])
    if loc.count()!=1 or not loc.is_visible():
        return [result("UX.STRESS","NOT TESTED","Exactly one visible text element required",scope=scope,severity="advisory")]
    value=scenario.get("text","") if scenario["kind"]=="long-text" else ""
    data=loc.evaluate("""(e,text)=>{
      if(e.childElementCount || ['INPUT','TEXTAREA','SCRIPT','STYLE','SELECT'].includes(e.tagName)) return null;
      const prev=e.textContent, w=document.documentElement.clientWidth;
      const before={pageOverflow:Math.max(0,document.documentElement.scrollWidth-w),
                    elementOverflow:Math.max(0,e.scrollWidth-e.clientWidth)};
      e.textContent=text;
      const after={pageOverflow:Math.max(0,document.documentElement.scrollWidth-w),
                   elementOverflow:Math.max(0,e.scrollWidth-e.clientWidth)};
      return {before,after,original:prev};
    }""",value)
    if data is None:return [result("UX.STRESS","NOT TESTED","Text-only leaf required",scope=scope,severity="advisory")]
    original=data.pop("original")
    try:
        # Keep test content and actual original user content out of the JSON trace.
        data.update({"kind":scenario["kind"],"selector":scenario["selector"],"text_length":len(value)})
        ref=evidence(out,stem,scenario,data,page)
        before,after=data["before"],data["after"]
        failed=after["pageOverflow"]>max(1,before["pageOverflow"]) or after["elementOverflow"]>max(1,before["elementOverflow"])
        return [result("UX.STRESS","FAIL" if failed else "PASS",
                       "Additional overflow after text substitution" if failed else "No additional measured horizontal overflow",
                       ref,scope,"advisory")]
    finally:loc.evaluate("(e,text)=>{e.textContent=text}",original)

def touch_scroll(page,scenario,scope,out,stem,mobile):
    if not mobile:return [result("WEB.GESTURES","NOT TESTED","Touch emulation required",scope=scope,severity="advisory")]
    loc=page.locator(scenario["selector"])
    if loc.count()!=1 or not loc.is_visible():return [result("WEB.GESTURES","NOT TESTED","Exactly one visible scroll target required",scope=scope,severity="advisory")]
    axis=scenario.get("axis","y"); prop="scrollTop" if axis=="y" else "scrollLeft"
    box=loc.bounding_box(); viewport=page.viewport_size
    if not box or not viewport:return [result("WEB.GESTURES","NOT TESTED","Scroll target geometry unavailable",scope=scope,severity="advisory")]
    l=max(box["x"],0);t=max(box["y"],0);r=min(box["x"]+box["width"],viewport["width"]);b=min(box["y"]+box["height"],viewport["height"])
    span=(b-t) if axis=="y" else (r-l)
    if span<80:return [result("WEB.GESTURES","NOT TESTED","Insufficient visible swipe surface",scope=scope,severity="advisory")]
    x=(l+r)/2;y=(t+b)/2
    distance=min(160,span*.6)
    if axis=="y": y+=distance/2
    else: x+=distance/2
    start=loc.evaluate("(e,p)=>e[p]",prop)
    session=page.context.new_cdp_session(page)
    page.evaluate("""() => {
      const samples=[];let active=true;
      const tick=t=>{samples.push(t);if(active)requestAnimationFrame(tick)};
      requestAnimationFrame(tick);
      window.__inspectorStopFrames=()=>{active=false;return samples.slice()};
    }""")
    try:
        session.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x,"y":y}]})
        for i in range(1,11):
            px=x-distance*i/10 if axis=="x" else x;py=y-distance*i/10 if axis=="y" else y
            session.send("Input.dispatchTouchEvent",{"type":"touchMove","touchPoints":[{"x":px,"y":py}]})
            page.wait_for_timeout(25)
        session.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
        page.wait_for_timeout(350)
        end=loc.evaluate("(e,p)=>e[p]",prop)
        times=page.evaluate("() => window.__inspectorStopFrames()")
    finally:session.detach()
    gaps=[round(b-a,2) for a,b in zip(times,times[1:]) if b>=a]
    data={"kind":"touch-scroll","selector":scenario["selector"],"axis":axis,
          "before":start,"after":end,"delta":end-start,
          "frame_intervals_ms":gaps,"max_interval_ms":max(gaps,default=None),
          "intervals_over_50ms":sum(g>50 for g in gaps),
          "note":"Chromium requestAnimationFrame sampling, not physical-device or compositor frame measurement."}
    ref=evidence(out,stem,scenario,data,page)
    passed=end-start>=scenario.get("minimum_scroll",30)
    rows=[result("WEB.GESTURES","PASS" if passed else "FAIL",
                 f"Emulated swipe scroll delta: {end-start:.1f}px",ref,scope,"advisory")]
    rows.append(result("WEB.MOTION","REVIEW" if len(gaps)>=5 else "NOT TESTED",
                       f"Lab frame callbacks: {len(gaps)} intervals, {data['intervals_over_50ms']} above 50ms; not an animation-quality verdict",
                       ref,scope,"advisory"))
    return rows

def observe_motion(page,scenario,scope,out,stem):
    loc=page.locator(scenario["selector"])
    if loc.count()!=1 or not loc.is_visible():
        return [result("WEB.MOTION","NOT TESTED","Exactly one visible motion target required",scope=scope,severity="advisory")]
    data=loc.evaluate("""(e,ms)=>new Promise(resolve=>{
      const frames=[];let start=null;
      function tick(t){
        if(start===null)start=t;
        const r=e.getBoundingClientRect(),s=getComputedStyle(e);
        const active=e.getAnimations().filter(a=>a.playState==='running');
        frames.push({t:Math.round((t-start)*100)/100,x:r.x,y:r.y,width:r.width,height:r.height,opacity:s.opacity,transform:s.transform,active:active.length});
        if(t-start<ms&&frames.length<240)requestAnimationFrame(tick);
        else resolve({frames,reduced_motion:matchMedia('(prefers-reduced-motion: reduce)').matches});
      }
      requestAnimationFrame(tick);
    })""",scenario.get("duration_ms",800))
    frames=data["frames"]
    data["kind"]="observe-motion"
    data["frame_intervals_ms"]=[round(b["t"]-a["t"],2) for a,b in zip(frames,frames[1:])]
    data["moving_frames"]=sum(any(abs(a[k]-b[k])>0.1 for k in ("x","y","width","height")) or a["transform"]!=b["transform"] for a,b in zip(frames,frames[1:]))
    data["note"]="Computed-style/geometry sampling; not compositor presentation or physical-device performance."
    ref=evidence(out,stem,scenario,data,page)
    active=any(f["active"] for f in frames) or data["moving_frames"]>0
    return [result("WEB.MOTION","REVIEW" if active else "NOT TESTED",
                   f"Observed {len(frames)} frame samples; {data['moving_frames']} moving intervals; reduced motion={data['reduced_motion']}. Manual motion review required." if active else "No active motion observed during sample interval",
                   ref,scope,"advisory")]

def large_list(page,scenario,scope,out,stem):
    loc=page.locator(scenario["selector"])
    if loc.count()!=1 or not loc.is_visible():
        return [result("UX.STRESS","NOT TESTED","Exactly one visible list container required",scope=scope,severity="advisory")]
    count=scenario.get("count",50)
    data=loc.evaluate("""(e,count)=>{
      const child=e.firstElementChild;
      if(!child || child.childElementCount || !['LI','DIV','P','SPAN'].includes(child.tagName) || child.id || child.hasAttribute('contenteditable'))return null;
      const before={pageOverflow:Math.max(0,document.documentElement.scrollWidth-document.documentElement.clientWidth),elementOverflow:Math.max(0,e.scrollWidth-e.clientWidth),items:e.childElementCount};
      const clones=[];
      for(let i=0;i<count;i++){
        const n=document.createElement(child.tagName);
        n.className=child.className;n.textContent=child.textContent;
        e.appendChild(n);clones.push(n);
      }
      window.__inspectorRemoveList=()=>clones.forEach(n=>n.remove());
      return {before,after:{pageOverflow:Math.max(0,document.documentElement.scrollWidth-document.documentElement.clientWidth),elementOverflow:Math.max(0,e.scrollWidth-e.clientWidth),items:e.childElementCount}};
    }""",count)
    if data is None:return [result("UX.STRESS","NOT TESTED","List must start with an inert text-only child",scope=scope,severity="advisory")]
    try:
        data["kind"]="large-list";data["added"]=count
        ref=evidence(out,stem,scenario,data,page)
        bad=any(data["after"][k]>max(1,data["before"][k]) for k in ("pageOverflow","elementOverflow"))
        return [result("UX.STRESS","FAIL" if bad else "PASS","Additional horizontal overflow after list expansion" if bad else "No additional horizontal overflow after list expansion",ref,scope,"advisory")]
    finally:page.evaluate("() => window.__inspectorRemoveList()")

def run_scenarios(page,scenarios,route,scope,out,stem,mobile):
    rows=[]
    for s in scenarios:
        if s["route"]!=route or s["kind"] in ("loading-state","error-state"):continue
        if s["kind"]=="touch-scroll" and not mobile:continue
        label=scope+" / "+s["id"]
        try:
            if s["kind"]=="touch-scroll":rows.extend(touch_scroll(page,s,label,out,stem,mobile))
            elif s["kind"]=="observe-motion":rows.extend(observe_motion(page,s,label,out,stem))
            elif s["kind"]=="large-list":rows.extend(large_list(page,s,label,out,stem))
            else:rows.extend(text_stress(page,s,label,out,stem))
        except Exception as exc:
            rows.append(result(RULES[s["kind"]],"NOT TESTED",f"Scenario failed to execute: {type(exc).__name__}",scope=label,severity="advisory"))
    return rows

def run_network_scenarios(ctx,base,scenarios,route,scope,out,stem):
    """Test a local page's UI against a held or mocked failing GET request."""
    rows=[]
    for s in scenarios:
        if s["route"]!=route or s["kind"] not in ("loading-state","error-state"):continue
        label=scope+" / "+s["id"]
        if not base:
            rows.append(result("UX.STRESS","NOT TESTED","Network-state scenarios require a local HTTP fixture",scope=label,severity="advisory"));continue
        page=ctx.new_page()
        held=[];hits=[];request_url=base.rstrip("/")+s["request_path"]
        def intercept(req):
            if req.request.method not in ("GET","HEAD"):
                req.abort();return
            hits.append(req.request.method)
            if s["kind"]=="loading-state":held.append(req)
            else:req.fulfill(status=503,content_type="application/json",body='{"error":"synthetic unavailable"}')
        try:
            page.route(lambda url:url==request_url,intercept)
            page.goto(base.rstrip("/")+route,wait_until="domcontentloaded",timeout=10000)
            deadline=time.monotonic()+s.get("timeout_ms",3000)/1000
            while not hits and time.monotonic()<deadline:page.wait_for_timeout(50)
            if not hits:
                rows.append(result("UX.STRESS","NOT TESTED","Configured GET request was not observed",scope=label,severity="advisory"));continue
            visible=False
            while time.monotonic()<deadline:
                loc=page.locator(s["selector"])
                if loc.count()==1 and loc.is_visible():visible=True;break
                page.wait_for_timeout(50)
            data={"kind":s["kind"],"request_path":s["request_path"],"intercepted_requests":len(hits),"expected_visible":visible,"pending_requests":len(held),"mock_status":503 if s["kind"]=="error-state" else None}
            ref=evidence(out,stem,s,data,page)
            rows.append(result("UX.STRESS","PASS" if visible else "FAIL","Expected state appeared while request was held or failed" if visible else "Expected state was not visible within the configured observation window",ref,label,"advisory"))
        except Exception as error:
            rows.append(result("UX.STRESS","NOT TESTED",f"Network scenario could not execute ({type(error).__name__})",scope=label,severity="advisory"))
        finally:
            for req in held:
                try:req.abort()
                except Exception:pass
            page.close()
    return rows
