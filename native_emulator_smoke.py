"""Real Android emulator smoke test; creates only a disposable Settings session."""
import argparse
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from native_audit import snapshot

BASE="http://127.0.0.1:4723"

def call(path,method="GET",payload=None,timeout=30):
    request=Request(BASE+path,method=method,data=json.dumps(payload).encode() if payload is not None else None,headers={"Content-Type":"application/json"})
    try:
        with urlopen(request,timeout=timeout) as response:
            return json.load(response)["value"]
    except HTTPError as error:
        raise RuntimeError(f"Appium HTTP {error.code}: {error.read(4000).decode(errors='replace')}") from error

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--out",type=Path,required=True);a=parser.parse_args()
    for attempt in range(60):
        try:
            if call("/status",timeout=2).get("ready"):break
        except Exception:pass
        time.sleep(1)
    else:raise RuntimeError("Appium did not become ready")
    session=call("/session","POST",{"capabilities":{"alwaysMatch":{
        "platformName":"Android","appium:automationName":"UiAutomator2",
        "appium:deviceName":"Android Emulator","appium:appPackage":"com.android.settings",
        "appium:appActivity":".Settings","appium:noReset":True,
        "appium:newCommandTimeout":120}}},timeout=180)["sessionId"]
    try:
        rows=snapshot(BASE,session,a.out,include_hierarchy=True)
        (a.out/"smoke-report.json").write_text(json.dumps({"scope":"Android emulator, system Settings fixture","checks":rows},indent=2))
        checks={row["id"]:row["status"] for row in rows}
        print(json.dumps(checks))
        assert checks["NATIVE.CAPTURE"]=="PASS",checks
        assert checks["NATIVE.HIERARCHY"]=="PASS",checks
        assert checks["RUNTIME"]=="NOT TESTED",checks
    finally:
        call("/session/"+session,"DELETE")
if __name__=="__main__":main()
