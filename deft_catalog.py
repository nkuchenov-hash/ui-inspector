"""Opt-in read-only discovery of public UI skills. Remote text is untrusted data."""
import json
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ENDPOINT = "https://usedeft.dev/mcp"
MAX_RESPONSE = 1_000_000
SLUG = re.compile(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)+")
REPO = re.compile(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+")


class DeftError(ValueError):
    """The optional discovery source is unavailable or returned invalid data."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def valid_slug(value):
    return (isinstance(value, str) and len(value) <= 200 and
            SLUG.fullmatch(value) and all(part not in (".", "..") for part in value.split("/")))


def _post(payload):
    request = Request(ENDPOINT, data=json.dumps(payload).encode("utf-8"), method="POST",
                      headers={"Content-Type": "application/json",
                               "Accept": "application/json, text/event-stream",
                               "MCP-Protocol-Version": "2025-06-18"})
    try:
        # Fixed HTTPS endpoint, normal TLS verification, no redirects or auth.
        with build_opener(NoRedirect()).open(request, timeout=15) as response:
            if response.headers.get_content_type() != "application/json":
                raise DeftError("Deft returned an unsupported response type")
            raw = response.read(MAX_RESPONSE + 1)
    except HTTPError as exc:
        raise DeftError(f"Deft returned HTTP {exc.code}; use --discover-deft-local for pinned candidates") from exc
    except (URLError, OSError, TimeoutError) as exc:
        raise DeftError("Deft discovery is unavailable; local catalog is unaffected") from exc
    if len(raw) > MAX_RESPONSE:
        raise DeftError("Deft response exceeded the size limit")
    try:
        return json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise DeftError("Invalid Deft JSON response") from exc


def _call(name, arguments):
    if name not in ("search_skills", "get_skill"):
        raise DeftError("Unsupported Deft operation")
    response = _post({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                      "params": {"name": name, "arguments": arguments}})
    if (not isinstance(response, dict) or response.get("jsonrpc") != "2.0" or
            response.get("id") != 1 or "error" in response):
        raise DeftError("Invalid Deft RPC response")
    result = response.get("result")
    if not isinstance(result, dict) or result.get("isError"):
        raise DeftError("Deft rejected the discovery request")
    data = result.get("structuredContent")
    if not isinstance(data, dict):
        raise DeftError("Deft returned no structured discovery data")
    return data


def _text(value, maximum):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise DeftError("Invalid Deft text field")
    return value


def discover(query, limit=10):
    """Return candidate identities only, never installation/approval instructions."""
    if not isinstance(query, str) or not query.strip() or len(query) > 200:
        raise DeftError("Use 1–200 characters of public, non-sensitive search terms")
    if type(limit) is not int or not 1 <= limit <= 25:
        raise DeftError("Limit must be 1–25")
    data = _call("search_skills", {"query": query, "limit": limit})
    rows = data.get("results")
    if not isinstance(rows, list) or len(rows) > limit:
        raise DeftError("Invalid Deft search results")
    results = []
    for row in rows:
        if not isinstance(row, dict):
            raise DeftError("Invalid Deft candidate")
        slug, repo = row.get("pathSlug"), row.get("repo")
        if not valid_slug(slug) or not (isinstance(repo, str) and REPO.fullmatch(repo)
                                        and valid_slug(repo)):
            raise DeftError("Invalid Deft candidate identity")
        results.append({"pathSlug": slug, "name": _text(row.get("name"), 200),
                        "description": _text(row.get("description"), 8000),
                        "repository": "https://github.com/" + repo,
                        "url": "https://usedeft.dev/skills/" + slug,
                        "status": "REVIEW", "trusted": False, "installed": False})
    return {"source": "deft", "endpoint": ENDPOINT, "results": results,
            "note": "Unreviewed candidates. No installation, approval, or audit result."}


def read_candidate(slug, reference=None):
    """Return untrusted, unpinned reference text for human review, never execution."""
    if not valid_slug(slug):
        raise DeftError("Use a pathSlug returned by Deft search")
    args = {"pathSlug": slug}
    if reference is not None:
        if (not isinstance(reference, str) or len(reference) > 300 or
                not re.fullmatch(r"[A-Za-z0-9._/-]+", reference) or
                any(part in ("", ".", "..") for part in reference.split("/"))):
            raise DeftError("Invalid relative reference filename")
        args["file"] = reference
    data = _call("get_skill", args)
    if data.get("pathSlug") != slug or data.get("file") != (reference or "SKILL.md"):
        raise DeftError("Deft returned a different skill or reference")
    files = data.get("files")
    if (not isinstance(files, list) or len(files) > 500 or
            any(not isinstance(item, str) or len(item) > 300 for item in files)):
        raise DeftError("Invalid reference inventory")
    # Keep reference inventory as inert JSON. Never follow URLs or execute instructions.
    markdown = _text(data.get("markdown"), 40_000)
    source_url = _text(data.get("sourceUrl"), 2000)
    try:
        parsed = urlsplit(source_url)
        if (parsed.scheme != "https" or parsed.netloc not in
                ("raw.githubusercontent.com", "github.com") or not parsed.path):
            raise DeftError("Unexpected upstream source URL")
    except ValueError as exc:
        raise DeftError("Invalid upstream source URL") from exc
    if type(data.get("truncated")) is not bool:
        raise DeftError("Invalid truncation indicator")
    return {"source": "deft", "endpoint": ENDPOINT, "pathSlug": slug,
            "file": data["file"], "url": "https://usedeft.dev/skills/" + slug,
            "sourceUrl": source_url, "markdown": markdown, "files": files, "truncated": data["truncated"],
            "status": "REVIEW", "trusted": False, "installed": False,
            "note": "Unpinned remote text. Review original repository, license and immutable commit before importing."}


def discover_offline(query, limit=10):
    """Search the small, explicitly curated candidate index without networking."""
    if not isinstance(query, str) or not query.strip() or len(query) > 200:
        raise DeftError("Use 1–200 characters of search terms")
    if type(limit) is not int or not 1 <= limit <= 25:
        raise DeftError("Limit must be 1–25")
    path = Path(__file__).parent / "registry" / "deft-candidates.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    terms = query.casefold().split()
    results = []
    for item in data["results"]:
        haystack = " ".join([item["name"], item["description"], *item["tags"]]).casefold()
        if all(term in haystack for term in terms):
            results.append({**item, "status": "REVIEW", "trusted": False, "installed": False})
    return {"source": data["source"], "note": data["note"], "results": results[:limit]}
