"""Render project audit views from private recorded evidence."""

import json
import re
from collections import Counter
from html import escape
from urllib.parse import urlencode

from audit_results import STATUSES
from panel_views import shell, table
from review_storage import read_review

RUN = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{8}")
CAPTURE = re.compile(r"screen-(\d+-\d+(?:-[a-z-]+)?)\.png")


def recorded_runs(home, projects):
    runs = []
    for project in projects:
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", project):
            continue
        for report in (home / "reports" / project).glob("*/report.json"):
            if not RUN.fullmatch(report.parent.name):
                continue
            try:
                doc = json.loads(report.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            runs.append((project, report.parent.name, doc))
    return sorted(runs, key=lambda run: run[1], reverse=True)


def report_link(project, run):
    return f"/reports/{project}/{run}/index.html"


def audits_view(runs, *, releases=False):
    title = "Releases" if releases else "Audits"
    entries = []
    seen = set()
    for project, run, doc in runs:
        if releases and project in seen:
            continue
        seen.add(project)
        verdict = doc["verdict"]
        if releases:
            gate = doc.get("gate", {})
            verdict += f' · {len(gate.get("blocking", []))} blocking, {len(gate.get("incomplete", []))} incomplete'
        entries.append(f'<section><h2>{escape(project)}</h2><p>{escape(verdict)}</p>'
                       f'<p>Source commit <code>{escape(doc["commit"][:12])}</code></p>'
                       f'<a href="{report_link(project, run)}">Audit {escape(run)}</a></section>')
    return shell(title, "".join(entries) or "<p>Run a project audit to see results here.</p>")


def query_value(query, field):
    return query.get(field, [""])[0]


def violations_view(runs, query):
    chosen = query_value(query, "status") or "FAIL"
    chosen = chosen if chosen in STATUSES else "FAIL"
    options = "".join(f'<option{" selected" if status == chosen else ""}>{escape(status)}</option>'
                      for status in STATUSES)
    rows = []
    for project, run, doc in runs[:50]:
        for row in doc["checks"]:
            if row["status"] == chosen:
                rows.append((project, run, row["id"], row["scope"], row["message"], row["evidence"]))
    form = f'<form><label>Status <select name="status">{options}</select></label><button>Apply</button></form>'
    links = "".join(f'<li><a href="{report_link(project, run)}">{escape(project)} · {escape(run)}</a></li>'
                    for project, run in dict.fromkeys((row[0], row[1]) for row in rows))
    data = table(("Project", "Audit", "Rule", "Scope", "Result", "Evidence"), rows[:250], "Audit findings")
    return shell("Violations", form + (data + f'<ul>{links}</ul>' if rows else "<p>No matching results.</p>"))


def design_view(runs):
    sections = []
    seen = set()
    for project, run, doc in runs:
        if project in seen:
            continue
        seen.add(project)
        rows = [row for row in doc["checks"]
                if row["id"] in {"DESIGN.TOKENS", "REPO.DESIGN.md"}
                or row.get("rule", {}).get("id") == "DESIGN.TOKENS"]
        counts = ", ".join(f"{count} {status}" for status, count in Counter(
                           row["status"] for row in rows).items())
        entries = "".join(f'<li>{escape(row["id"])} · {escape(row["message"])}</li>' for row in rows[:30])
        sections.append(f'<section><h2>{escape(project)}</h2><p>{escape(counts)}</p><ul>{entries}</ul>'
                        f'<a href="{report_link(project, run)}">Open latest audit</a></section>')
    return shell("Design systems", "".join(sections) or "<p>Run a project audit to review its design contract.</p>")


def lab_view(home, runs, query, *, reviewer=None, csrf=None, review_states=None):
    for project, run, doc in runs:
        if project == query_value(query, "project") and run == query_value(query, "run"):
            selected = (project, run, doc)
            break
    else:
        selected = runs[0] if runs else None
    if not selected:
        return shell("Lab", "<p>Run a browser audit to capture screens.</p>")
    project, run, doc = selected
    checks = doc["checks"]
    directory = home / "reports" / project / run
    prefix = f"/reports/{project}/{run}/"
    available = {}
    for row in checks:
        image = row["evidence"]
        if row["id"] == "WEB.HTTP" and row["status"] == "PASS" and CAPTURE.fullmatch(image):
            available[image] = row["scope"]
    links = []
    for item_project, item_run, _ in runs[:30]:
        view_link = urlencode({"project": item_project, "run": item_run})
        links.append(f'<li><a href="/lab?{escape(view_link, quote=True)}">{escape(item_project)} · '
                     f'{escape(item_run)}</a></li>')
    body = f'<h2>{escape(project)} · {escape(run)}</h2>'
    body += '<details><summary>Choose audit</summary><ul>' + "".join(links) + "</ul></details>"
    if not available:
        return shell("Lab", body + "<p>This audit has no successful browser captures.</p>")
    image = query_value(query, "capture")
    image = image if image in available else next(iter(available))
    captures = "".join(f'<option value="{name}"{" selected" if name == image else ""}>'
                       f'{escape(scope)}</option>' for name, scope in available.items())
    body += (f'<form><input type="hidden" name="project" value="{escape(project)}">'
             f'<input type="hidden" name="run" value="{escape(run)}">'
             f'<label>Capture <select name="capture">{captures}</select></label><button>Show</button></form>')
    stem = CAPTURE.fullmatch(image).group(1)
    markup = f'<img src="{prefix}{image}" alt="Capture of {escape(available[image], quote=True)}">'
    element_path = directory / f"elements-{stem}.json"
    overlay = ""
    if element_path.is_file():
        elements = json.loads(element_path.read_text(encoding="utf-8"))
        try:
            index = int(query_value(query, "element"))
        except ValueError:
            index = -1
        if elements:
            options = ['<option value="">Select a control</option>']
            options.extend(f'<option value="{number}"{" selected" if number == index else ""}>'
                           f'{escape(element["name"])}</option>' for number, element in enumerate(elements))
            body += (f'<form><input type="hidden" name="project" value="{escape(project)}">'
                     f'<input type="hidden" name="run" value="{escape(run)}">'
                     f'<input type="hidden" name="capture" value="{image}">'
                     f'<label>Element <select name="element">{"".join(options)}</select></label>'
                     '<button>Inspect</button></form>')
        if 0 <= index < len(elements):
            element = elements[index]
            left, top, width, height = (value * 100 for value in element["rect"])
            overlay = (f'<span class="capture-outline" aria-hidden="true" '
                       f'style="left:{left:.3f}%;top:{top:.3f}%;width:{width:.3f}%;height:{height:.3f}%"></span>')
            body += table(("Computed property", "Value"), element["style"].items(), "Selected element styles")
    body += f'<div class="capture-pair"><figure><figcaption>Current</figcaption><div class="capture">{markup}{overlay}</div></figure>'
    refs = {ref for row in checks if row["scope"] == available[image]
            for ref in row["evidence"].split(" | ")}
    baseline = f"baseline-{stem}.png"
    if baseline in refs and (directory / baseline).is_file():
        body += (f'<figure><figcaption>Approved baseline</figcaption>'
                 f'<img src="{prefix}{baseline}" alt="Approved baseline screenshot"></figure>')
    body += '</div>'
    for artifact, label in ((f"diff-{stem}.png", "Pixel differences"),
                            (f"axe-{stem}.json", "Accessibility evidence"),
                            (f"layout-{stem}.json", "Layout-shift measurements")):
        if artifact in refs and (directory / artifact).is_file():
            body += f'<p><a href="{prefix}{artifact}">{label}</a></p>'
    scenarios = {}
    for row in checks:
        if not row["scope"].startswith(available[image] + " / "):
            continue
        if row["id"] not in ("UX.STRESS", "WEB.GESTURES", "WEB.MOTION"):
            continue
        group = scenarios.setdefault(row["scope"], {"rows": [], "refs": set()})
        group["rows"].append((row["id"], row["status"], row["message"]))
        group["refs"].update(ref for ref in row["evidence"].split(" | ")
                             if re.fullmatch(r"scenario-\d+-\d+(?:-[a-z-]+)?-[a-z0-9][a-z0-9_-]{0,39}\.(?:png|json)", ref)
                             and (directory / ref).is_file())
    if scenarios:
        body += "<section><h2>Interaction scenarios</h2>"
        for scope, group in scenarios.items():
            body += f"<h3>{escape(scope.split(' / ')[-1])}</h3>"
            body += table(("Rule", "Status", "Result"), group["rows"], "Scenario results")
            for ref in sorted(group["refs"]):
                if ref.endswith(".png"):
                    body += f'<figure><figcaption>Scenario capture</figcaption><img src="{prefix}{ref}" alt="Screenshot after local scenario"></figure>'
                else:
                    body += f'<p><a href="{prefix}{ref}">Scenario measurement JSON</a></p>'
        body += "</section>"
    body += '<section><h2>AI design review</h2><p>Expert observations do not change the automatic release gate.</p>'
    state = (review_states or {}).get((project,run,image))
    if state:
        body += f'<p role="status">{escape(state)}</p>'
    doc = read_review(directory,image)
    if doc:
        body += f'<p>{escape(doc["model"])} · {escape(doc["timestamp"])} · {escape(doc["status"])}</p>'
        for row in doc["checks"]:
            body += f'<p><strong>{escape(row["id"])}</strong> · {escape(row["message"])}</p>'
            if row.get("suggestion"):body += f'<p>{escape(row["suggestion"])}</p>'
        if not doc["checks"]:body += '<p>No observations returned; this is not a pass.</p>'
    if reviewer and csrf:
        body += (f'<p>Selected screenshot will be sent to the configured local provider: {escape(reviewer["model"])}. Review the capture for sensitive information first.</p>'
                 f'<form method="post" action="/review"><input type="hidden" name="csrf" value="{escape(csrf,quote=True)}">'
                 f'<input type="hidden" name="id" value="{escape(project,quote=True)}">'
                 f'<input type="hidden" name="run" value="{escape(run,quote=True)}">'
                 f'<input type="hidden" name="capture" value="{escape(image,quote=True)}">'
                 '<label>Approved design context (optional)<textarea name="context" maxlength="2000" rows="3"></textarea></label>'
                 '<button>Run local AI review</button></form>')
    else:
        body += '<p>No local vision provider configured. Configure the endpoint and model at startup.</p>'
    body += '</section>'
    return shell("Lab", body)
