"""Collect laboratory layout-shift evidence within the captured interval."""

import json

from audit_results import result

OBSERVER = """() => {
    if (window.__uiInspectorShifts) return;
    if (!PerformanceObserver.supportedEntryTypes.includes('layout-shift')) return;
    const entries = [];
    const collect = batch => {
        for (const entry of batch) {
            if (!entry.hadRecentInput) entries.push({time: entry.startTime, value: entry.value});
        }
    };
    const observer = new PerformanceObserver(list => collect(list.getEntries()));
    observer.observe({type: 'layout-shift', buffered: true});
    window.__uiInspectorShifts = () => {
        collect(observer.takeRecords());
        return {entries, duration: performance.now()};
    };
}"""


def largest_window(entries):
    highest, total = 0, 0
    start, previous = None, None
    for entry in sorted(entries, key=lambda event: event["time"]):
        time = entry["time"]
        if start is None or time - previous >= 1000 or time - start >= 5000:
            start, total = time, 0
        total += entry["value"]
        highest = max(highest, total)
        previous = time
    return highest


def layout_shift(page, scope, out, stem):
    data = page.evaluate("() => window.__uiInspectorShifts?.() ?? null")
    if data is None:
        return result("WEB.CLS", "NOT TESTED", "Layout Shift API unavailable.",
                      scope=scope, severity="advisory")
    score = largest_window(data["entries"])
    data["score"] = score
    ref = f"layout-{stem}.json"
    (out / ref).write_text(json.dumps(data, indent=2), encoding="utf-8")
    return result("WEB.CLS", "FAIL" if score > 0.1 else "PASS",
                  f"Largest layout-shift window {score:.3f} in {data['duration']:.0f} ms",
                  ref, scope, "advisory")
