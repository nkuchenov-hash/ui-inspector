"""Inventory repository conventions without running target code."""

from collections import defaultdict
from pathlib import PurePosixPath
from subprocess import CalledProcessError, DEVNULL, TimeoutExpired, check_output


def tracked_paths(root):
    try:
        result = check_output(["git", "-C", str(root), "ls-files", "-z", "--cached"],
                              timeout=15, stderr=DEVNULL)
    except (OSError, CalledProcessError, TimeoutExpired):
        return []
    return [PurePosixPath(name) for name in result.decode("utf-8", "replace").split("\0") if name]


def inventory(root):
    groups = defaultdict(list)
    for path in tracked_paths(root):
        name = path.name.lower()
        parent = path.parent
        label = None
        if name in {"agents.md", "claude.md", "gemini.md", "copilot-instructions.md", ".cursorrules"}:
            label = "agent_documents"
        elif name == "skill.md":
            label = "skills"
        elif name in {"design.md", "architecture.md", "contributing.md"} or "adr" in parent.parts:
            label = "design_and_architecture"
        elif parent.parts[:2] == (".github", "workflows"):
            label = "workflows"
        elif name in {"package.json", "pyproject.toml", "pubspec.yaml", "build.gradle", "build.gradle.kts",
                      "cargo.toml", "package.swift", "requirements.txt"} or path.suffix in {".csproj", ".sln"}:
            label = "stack_manifests"
        elif any(part in {"tests", "test", "__tests__", "e2e"} for part in parent.parts):
            label = "tests"
        elif "token" in path.stem.lower() or any(
            part in {"components", ".storybook", "design-system"} for part in parent.parts
        ):
            label = "design_system_candidates"
        if label:
            groups[label].append(path.as_posix())
    result = {key: {"count": len(paths), "sample": sorted(paths)[:40]}
              for key, paths in sorted(groups.items())}
    duplicates = defaultdict(list)
    for skill in groups.get("skills", []):
        duplicates[PurePosixPath(skill).parent.name].append(skill)
    result["skill_name_collisions"] = {name: paths for name, paths in duplicates.items() if len(paths) > 1}
    return result
