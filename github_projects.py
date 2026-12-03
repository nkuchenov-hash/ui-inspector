"""Fetch a GitHub branch into an isolated, read-only audit checkout."""
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit


def repository_name(value):
    if value.startswith("https://"):
        url = urlsplit(value)
        if url.netloc != "github.com" or url.query or url.fragment:
            raise ValueError("Expected a GitHub repository URL")
        value = url.path.strip("/")
    value = value.removesuffix(".git")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]*/[a-zA-Z0-9_.-]+", value):
        raise ValueError("Expected a GitHub repository in owner/name form")
    if value.split("/")[1] in (".", ".."):
        raise ValueError("Invalid repository name")
    return value


def git(*args):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=" + os.devnull, "-c", "protocol.allow=never",
         "-c", "protocol.https.allow=always", *args],
        env=env, capture_output=True, timeout=180, check=False,
    )
    if result.returncode:
        raise ValueError("GitHub checkout failed. Verify the branch and local GitHub access.")
    return result.stdout.decode().strip()


def snapshot(home, project_id, repository, branch=None):
    repository = repository_name(repository)
    if branch:
        if branch.startswith("-") or branch == "HEAD":
            raise ValueError("Select an explicit branch name or leave the field blank.")
        git("check-ref-format", "--branch", branch)
    base = home / "checkouts" / project_id
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=base) as temp:
        checkout = Path(temp) / "source"
        options = ["--branch", branch] if branch else []
        git("clone", "--depth", "1", "--no-tags", "--no-recurse-submodules", "--single-branch",
            *options, "--", "https://github.com/" + repository + ".git", str(checkout))
        revision = git("-C", str(checkout), "rev-parse", "HEAD")
        git("-C", str(checkout), "checkout", "--detach", revision)
        dest = base / revision
        if not dest.exists():
            checkout.rename(dest)
        return dest
