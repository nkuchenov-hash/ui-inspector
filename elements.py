"""Extract a bounded set of visible controls for the screenshot inspector."""

import json

CONTROLS = """() => {
    const list = [];
    const elements = document.querySelectorAll(
        'button, a[href], input, select, textarea, [role], h1, h2, img');
    for (const element of elements) {
        const rect = element.getBoundingClientRect();
        const style = getComputedStyle(element);
        const left = Math.max(0, rect.left), top = Math.max(0, rect.top);
        const right = Math.min(innerWidth, rect.right), bottom = Math.min(innerHeight, rect.bottom);
        if (right <= left || bottom <= top || style.visibility !== 'visible') continue;
        list.push({
            name: element.tagName.toLowerCase() + (element.id ? '#' + element.id.slice(0, 100) : ''),
            rect: [left / innerWidth, top / innerHeight, (right-left) / innerWidth,
                   (bottom-top) / innerHeight],
            style: {color: style.color, 'font-size': style.fontSize, 'font-weight': style.fontWeight,
                    'border-radius': style.borderRadius},
        });
        if (list.length >= 100) break;
    }
    return list;
}"""


def capture_controls(page, directory, stem):
    data = page.evaluate(CONTROLS)
    (directory / f"elements-{stem}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
