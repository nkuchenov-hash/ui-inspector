"""Sample rendered interaction states in isolated local test pages.

Filmstrips do not certify frame rate, touch or native motion.
"""
import io, json, re, time
from audit_results import result

def capture_motion(page,scope,out,stem,cfg,enabled):
    specs=cfg.get("motion_evidence",[])
    if not specs:return []
    from PIL import Image,ImageDraw
    route=scope.split(" @ ",1)[0]
    width=page.viewport_size["width"]
    rows=[]
    for spec in specs:
        if route not in spec["routes"] or width not in spec["widths"]:continue
        name=spec["id"]
        if not re.fullmatch(r"[a-z0-9-]{1,40}",name):raise ValueError("Invalid motion id")
        if not enabled:
            rows.append(result("DESIGN.MOTION.EVIDENCE","NOT TESTED","Local isolated fixture required",scope=scope,severity="advisory"));continue
        loc=page.locator(spec["selector"]).first
        if not loc.count() or not loc.is_visible() or loc.is_disabled():
            rows.append(result("DESIGN.MOTION.EVIDENCE","NOT TESTED",name+": target unavailable",scope=scope,severity="advisory"));continue
        box=loc.bounding_box()
        if not box or box["x"]<0 or box["y"]<0 or box["x"]+box["width"]>width or box["y"]+box["height"]>page.viewport_size["height"]:
            rows.append(result("DESIGN.MOTION.EVIDENCE","NOT TESTED",name+": target outside viewport",scope=scope,severity="advisory"));continue
        x=max(0,box["x"]-12);y=max(0,box["y"]-12)
        crop={"x":x,"y":y,"width":min(width-x,box["width"]+24),"height":min(page.viewport_size["height"]-y,box["height"]+24)}
        frames=[];times=[];start=time.monotonic()
        def frame(label):
            raw=page.screenshot(clip=crop,animations="allow",timeout=5000)
            frames.append((label,Image.open(io.BytesIO(raw)).convert("RGB")))
            times.append({"state":label,"elapsed_ms":round((time.monotonic()-start)*1000)})
        try:
            page.mouse.move(0,0);frame("rest")
            page.mouse.move(box["x"]+box["width"]/2,box["y"]+box["height"]/2);frame("hover")
            page.mouse.down()
            try:
                frame("press")
                page.wait_for_timeout(80);frame("held")
            finally:
                page.mouse.move(0,0);page.mouse.up()
            frame("release");page.wait_for_timeout(160);frame("settled")
            cellw=max(im.width for _,im in frames);cellh=max(im.height for _,im in frames)
            sheet=Image.new("RGB",(cellw*3,(cellh+22)*2),"#171717");draw=ImageDraw.Draw(sheet)
            for i,(label,im) in enumerate(frames):
                xx=(i%3)*cellw;yy=(i//3)*(cellh+22);sheet.paste(im,(xx,yy+22));draw.text((xx+4,yy+4),label,fill="white")
            filename=f"motion-{stem}-{name}.png";meta=f"motion-{stem}-{name}.json"
            sheet.save(out/filename);(out/meta).write_text(json.dumps({"selector":spec["selector"],"times":times,"note":"Sampled screenshots; capture latency affects elapsed times. Mouse probe, not physical touch."},indent=2))
            rows.append(result("DESIGN.MOTION.EVIDENCE","REVIEW",name+": actual rendered rest, hover, press, hold, release and settled frames; visual motion quality requires review",filename+" | "+meta,scope,"advisory"))
        except Exception as e:
            rows.append(result("DESIGN.MOTION.EVIDENCE","NOT TESTED",name+": "+type(e).__name__,scope=scope,severity="advisory"))
    return rows
