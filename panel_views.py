"""Shared markup for the inspector panel and its reviewed catalogs."""

from html import escape

from rule_registry import guidelines, sources, skill_matrix

STYLE = """
:root{color-scheme:light dark;--gap:12px;--rule:1px solid GrayText}
*{box-sizing:border-box}
body{background:Canvas;color:CanvasText;font:15px/1.5 system-ui;margin:0}
main,nav{max-width:1100px;margin:auto;padding:16px 24px}
nav{display:flex;flex-wrap:wrap;gap:8px 16px;border-bottom:var(--rule)}
h1{font-size:28px;margin:0 0 16px}h2{font-size:19px;margin:0 0 8px}
section{padding:16px 0;border-bottom:var(--rule)}
label{display:block;margin:var(--gap) 0}
input:not([type=hidden]),button,select,textarea{min-height:44px;font:inherit;border:var(--rule);border-radius:4px;padding:8px 12px}
input:not([type=hidden]),textarea{display:block;width:min(100%,480px)}
a{color:inherit;text-underline-offset:3px;overflow-wrap:anywhere}
:focus-visible{outline:2px solid Highlight;outline-offset:2px}
.scroll{overflow:auto}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;vertical-align:top;padding:8px 12px;border-bottom:var(--rule);overflow-wrap:anywhere}
td:first-child{min-width:110px}
summary{cursor:pointer;min-height:28px}
figure{margin:16px 0;min-width:0}
.capture-pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:16px}
.capture{position:relative;width:fit-content;max-width:100%}
.capture img{display:block}
.capture-outline{pointer-events:none;position:absolute;outline:2px solid #1976ff}
img{max-width:100%;height:auto}
@media (max-width:520px){main,nav{padding:12px}}
"""


def shell(title, body):
    title = escape(title)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title} · UI Inspector</title>
<style>{STYLE}</style></head><body><nav aria-label="Main">
<a href="/">Projects</a><a href="/skills">Skills</a><a href="/rules">Rules</a>
<a href="/design-systems">Design systems</a><a href="/lab">Lab</a><a href="/audits">Audits</a>
<a href="/violations">Violations</a><a href="/history">History</a><a href="/releases">Releases</a>
<a href="/settings">Settings</a></nav><main><h1>{title}</h1>{body}</main></body></html>"""


def table(headers, rows, label):
    head = "".join(f'<th scope="col">{escape(heading)}</th>' for heading in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in row) + "</tr>" for row in rows)
    return (f'<div class="scroll" role="region" tabindex="0" aria-label="{escape(label)}">'
            f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def rules_view():
    entries = []
    for rule in guidelines():
        summary = escape(f'{rule["id"]} · {rule["description"]}')
        meta = escape(f'{rule["category"]} · {rule["severity"]} · {rule["status"]}')
        entries.append(f'<section><details><summary>{summary}</summary><p>{meta}</p>'
                       f'<p>{escape(rule["pass_criterion"])}</p>'
                       f'<p>{escape(rule["remediation"])}</p></details></section>')
    return shell("Rules", "".join(entries))


def skills_view():
    return shell("Skills", table(
        ("Source", "Revision", "License", "Profiles and packages", "Status"),
        ((s["id"], s.get("revision", "—")[:12], s.get("license", "—"),
          ", ".join(f"{profile}: {', '.join(names)}" for profile, names in s.get("profiles", {}).items()),
          s["status"]) for s in sources()), "Skill sources") + "<section><h2>Skill coverage</h2><p>Related checks are not proof of complete coverage or actual skill use.</p>" + table(("Skill", "Related evidence", "Expert review", "Scope"), ((entry["name"], ", ".join(entry["related_checks"]) or "—", ", ".join(entry["review_checks"]) or "—", entry["scope"]) for entry in skill_matrix()), "Skill coverage matrix") + "</section>")
