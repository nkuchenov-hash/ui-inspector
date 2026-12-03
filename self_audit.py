"""Audit the real authenticated loopback panel with the inspector's own rules."""
import argparse
from datetime import datetime, timezone
import json
import tempfile
from pathlib import Path
from threading import Thread

from app import create_server
from inspector import run
from projects import add

ROOT = Path(__file__).resolve().parent


def self_audit(out):
    config = json.loads((ROOT / "ui-inspector.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        add(home, "ui-inspector", ROOT)
        server, token = create_server(home, port=0)
        base = f"http://127.0.0.1:{server.server_port}"
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:

            cookie = {"name": "inspector", "value": token, "url": base, "httpOnly": True}
            run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-00000000"
            existing_run = home / "reports" / "ui-inspector" / run_id
            run(ROOT, {**config, "routes": ["/"], "widths": [390]}, base, existing_run, auth_cookie=cookie)
            return run(ROOT, config, base, out, auth_cookie=cookie)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    doc = self_audit(args.out)
    print(doc["verdict"])
    raise SystemExit(int(doc["verdict"] in ("BLOCK", "INCOMPLETE")))
