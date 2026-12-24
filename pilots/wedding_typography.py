"""Read-only live public wedding typography/layout/accessibility pilot.
No project edits, no guest routes, no auth, no screenshots uploaded. The experimental
CSS is injected into an ephemeral browser only; the site's production state is unchanged.
"""
import json
from playwright.sync_api import sync_playwright

URLS = {"welcome": "https://nikitakristina.ru/", "day17": "https://nikitakristina.ru/program.html?lang=ru&day=17"}
WIDTHS = (320, 390, 1280)
MEASURE = r"""(scope) => {
 const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'&&e.closest('[hidden]')===null};
 const text=e=>e.innerText?.trim().replace(/\s+/g,' ')||e.textContent.trim().replace(/\s+/g,' ');
 const attrs=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();return {text:text(e).slice(0,100),tag:e.tagName,role:e.getAttribute('data-w-type'),defaultRole:e.getAttribute('data-w-heading-default'),family:s.fontFamily,size:parseFloat(s.fontSize),weight:s.fontWeight,leading:+(parseFloat(s.lineHeight)/parseFloat(s.fontSize)).toFixed(2),numeric:s.fontVariantNumeric,width:Math.round(r.width),overflow:r.left < -1 || r.right > innerWidth+1}};
 const lineLengths=e=>{const byY=new Map();const walk=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);let n;while(n=walk.nextNode()){for(let i=0;i<n.length;i++){const range=document.createRange();range.setStart(n,i);range.setEnd(n,i+1);const r=range.getBoundingClientRect();if(r.width>0&&r.height>0){const y=Math.round(r.top/4)*4;byY.set(y,(byY.get(y)||0)+1)}}}return [...byY.values()]};
 const p=Array.from(document.querySelectorAll(scope==='welcome'?'.welcome p':'.programme-description p:not(.pd-date), .pd-steps li > p')).filter(e=>visible(e)&&text(e).length>35);
 const heads=Array.from(document.querySelectorAll(scope==='welcome'?'.welcome h2,.welcome-call,.welcome-event':'.pd-main-title,.programme-description h3,.programme-description h4,.programme-description h5,.pd-steps li > h5')).filter(visible);
 const times=Array.from(document.querySelectorAll('.pd-steps time,.pd-fact-clock')).filter(visible);
 const nav=Array.from(document.querySelectorAll('.programme-tabs [role=tab],.programme-tabs button')).filter(visible).map(e=>{let r=e.getBoundingClientRect();return {...attrs(e),height:Math.round(r.height)}});
 const body=p.map(e=>{let a=attrs(e);let lens=lineLengths(e);return {...a,maxLine:Math.max(0,...lens),lines:lens.length}});
 const faces=Array.from(document.fonts).map(f=>({family:f.family,weight:f.weight,style:f.style,status:f.status})).filter(f=>/Great Vibes|Manrope|Georgia|Cormorant|PT Serif/i.test(f.family));
 const labels=Array.from(document.querySelectorAll('.pd-fact span,.welcome-venue,.hero-place')).filter(visible).map(attrs);
 const sectionText=['Как пройдёт день','Чем заняться в Марьино'];
 return {viewport:innerWidth,scrollWidth:document.documentElement.scrollWidth,heads:heads.map(attrs).slice(0,15),body:body.slice(0,12),times:times.map(attrs).slice(0,7),tabs:nav,labels:labels.slice(0,8),fontFaces:faces,bodyCount:body.length,bodyBelowFloor:body.filter(x=>x.size<(innerWidth<=700?18:20)),bodyOverflow:body.filter(x=>x.overflow),longLines:body.filter(x=>x.maxLine>75)};
}"""

def capture(page, label, width):
    response = page.goto(URLS[label], wait_until="domcontentloaded", timeout=45000)
    if response is None or response.status >= 400:
        raise RuntimeError(f"Public page returned HTTP {response.status if response else 'unknown'}")
    page.get_by_text("Дорогие друзья!" if label == "welcome" else "Регистрация брака", exact=True).first.wait_for(timeout=25000)
    page.evaluate("document.fonts.ready")
    data = page.evaluate(MEASURE, label)
    print("PILOT_BASELINE", label, width, json.dumps(data, ensure_ascii=False))
    if label == "day17":
        # Explicitly test only the two over-emphasized sections; do not alter any live file.
        changed = page.evaluate("""width=>{let changed=[];for(const e of document.querySelectorAll('h4')){const t=e.textContent.trim().replace(/\\s+/g,' ');if(['Как пройдёт день','Чем заняться в Марьино'].includes(t)){e.style.setProperty('font-size',width<=700?'44px':'62px','important');e.style.setProperty('font-weight','400','important');e.style.setProperty('line-height','1.2','important');changed.push(t)}}return changed}""", width)
        after = page.evaluate(MEASURE, label)
        print("PILOT_TRIAL", width, json.dumps({"changed":changed,"heads":after["heads"],"scrollWidth":after["scrollWidth"],"bodyBelowFloor":after["bodyBelowFloor"],"bodyOverflow":after["bodyOverflow"]},ensure_ascii=False))
        tabs=page.get_by_role("tab")
        if tabs.count()>=2 and tabs.first.is_visible():
            tabs.first.focus()
            before=tabs.first.get_attribute("aria-selected")
            tabs.first.press("ArrowRight")
            page.wait_for_timeout(200)
            print("PILOT_KEYBOARD",width,json.dumps({"beforeFirstSelected":before,"secondSelected":tabs.nth(1).get_attribute("aria-selected"),"focus":page.evaluate("document.activeElement?.textContent?.trim()")},ensure_ascii=False))

def main():
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        for width in WIDTHS:
            context=browser.new_context(viewport={"width":width,"height":900}, locale="ru-RU", device_scale_factor=1,service_workers="block")
            context.route("**/*",lambda route: route.continue_() if route.request.method in ("GET","HEAD") else route.abort())
            page=context.new_page()
            for label in URLS:
                capture(page,label,width)
            context.close()
        browser.close()

if __name__=="__main__":
    main()
