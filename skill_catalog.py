"""Import reviewed source packages by immutable Git revision and verify their license."""

import argparse
import io
import json
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path

from github_projects import git, repository_name
from rule_registry import sources
from skills_manager import digest_tree


def archive_files(checkout, revision, paths, output):
    archive = subprocess.check_output(
        ["git", "-C", str(checkout), "archive", "--format=tar", revision, "--", *paths],
        timeout=30
    )
    with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
        for member in bundle.getmembers():
            if not (member.isfile() or member.isdir()):
                raise ValueError(f"Unsupported archived entry: {member.name}")
        bundle.extractall(output, filter="data")


def add_version(library, source_id, name, checkout):
    records = {record["id"]: record for record in sources()}
    source = records.get(source_id)
    if not source or not source.get("installable"):
        raise ValueError("Source has no approved package import")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name) or not any(
        name in names for names in source["profiles"].values()
    ):
        raise ValueError("Package is not in the reviewed source inventory")
    revision = source["revision"]
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Source requires a full commit pin")
    package = source["skill_path"] + "/" + name
    license_path = source["license_path"]
    dest = library / source_id / name / revision
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        staging = Path(temp)
        paths = [package, license_path]
        # Preserve any root-level Apache notices with the imported package.
        for notice in ("NOTICE", "NOTICE.txt", "NOTICE.md"):
            probe = subprocess.run(["git", "-C", str(checkout), "cat-file", "-e", revision + ":" + notice], capture_output=True, timeout=10)
            if probe.returncode == 0: paths.append(notice)
        archive_files(checkout, revision, paths, staging)
        license_text = (staging / license_path).read_text(encoding="utf-8")
        if not license_text.strip():
            raise ValueError("License missing from the pinned revision")
        payload = staging / package
        if not (payload / "LICENSE").exists():
            (payload / "LICENSE").write_text(license_text, encoding="utf-8")
        for notice in paths[2:]:
            target = payload / notice
            if not target.exists(): target.write_bytes((staging / notice).read_bytes())
        digest = digest_tree(payload)
        manifest = {
            "source": source_id, "url": source["url"], "name": name, "revision": revision,
            "license": source["license"], "sha256": digest,
        }
        version = staging / "version"
        version.mkdir()
        payload.rename(version / name)
        (version / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        if dest.exists():
            existing = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
            if existing != manifest or digest_tree(dest / name) != digest:
                raise ValueError("Existing version failed integrity verification")
        else:
            version.rename(dest)
    return manifest



def fetch_version(library, source_id, name):
    source = next((entry for entry in sources() if entry["id"] == source_id), None)
    if not source or not source.get("installable"):
        raise ValueError("Source has no approved package import")
    repo = repository_name(source["url"])
    revision = source["revision"]
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Source requires a full commit pin")
    with tempfile.TemporaryDirectory() as temp:
        git("-C", temp, "init", "--bare")
        git("-C", temp, "fetch", "--depth", "1", "--no-tags",
            "https://github.com/" + repo + ".git", revision)
        return add_version(library, source_id, name, Path(temp))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home() / ".ui-inspector" / "skills")
    parser.add_argument("--platform", choices=("web", "expo", "native", "unknown"))
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--import-package", nargs=3, metavar=("SOURCE", "PACKAGE", "CHECKOUT"))
    operation.add_argument("--fetch-package", nargs=2, metavar=("SOURCE", "PACKAGE"))
    operation.add_argument("--discover-deft", metavar="PUBLIC_QUERY", help="Search unreviewed public Deft candidates (explicit network request)")
    operation.add_argument("--discover-deft-local", metavar="QUERY", help="Search three pinned Deft candidates offline")
    operation.add_argument("--read-deft", metavar="PATH_SLUG", help="Read unreviewed Deft reference text")
    parser.add_argument("--deft-reference", metavar="FILE", help="Relative reference filename for --read-deft")
    parser.add_argument("--deft-limit", type=int, default=10, help="Deft search result limit (1–25)")
    args = parser.parse_args()
    if args.deft_reference and not args.read_deft:
        parser.error("--deft-reference requires --read-deft")
    if args.discover_deft is not None or args.discover_deft_local is not None or args.read_deft is not None:
        from deft_catalog import DeftError, discover, discover_offline, read_candidate
        try:
            result = (discover(args.discover_deft, args.deft_limit) if args.discover_deft is not None
                      else discover_offline(args.discover_deft_local, args.deft_limit) if args.discover_deft_local is not None
                      else read_candidate(args.read_deft, args.deft_reference))
        except DeftError as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return
    if args.fetch_package:
        result = fetch_version(args.home, *args.fetch_package)
    elif args.import_package:
        source_id, name, checkout = args.import_package
        result = add_version(args.home, source_id, name, Path(checkout).resolve())
    else:
        result = [record for record in sources()
                  if not args.platform or args.platform in record.get("profiles", {})]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
