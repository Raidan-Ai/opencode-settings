#!/usr/bin/env python3
"""Build a clean, provider-neutral OpenCode 2 profile from upstream skills."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
MARKER = ".raidan-managed.json"

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def git(*args):
    return subprocess.check_output(["git", *map(str, args)], text=True, encoding="utf-8", errors="replace").strip()

def safe_name(name):
    return bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)) and len(name) <= 64

def skills_at(root):
    if not root.is_dir():
        raise ValueError(f"Upstream skill root not found: {root}")
    for path, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "node_modules")
        if "SKILL.md" not in files:
            continue
        folder = Path(path)
        dirs[:] = []
        if not safe_name(folder.name):
            continue
        content = (folder / "SKILL.md").read_text(encoding="utf-8-sig")
        match = re.match(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", content, re.S)
        if not match or not re.search(r"(?m)^description\s*:", match.group(1)):
            continue
        yield folder

def copy_skill(folder, destination, checkout):
    # Never follow an upstream link outside its checkout.
    for entry in [folder, *folder.rglob("*")]:
        if entry.is_symlink() and not entry.resolve().is_relative_to(checkout.resolve()):
            raise ValueError(f"Unsafe upstream symlink: {entry}")
    shutil.copytree(folder, destination, ignore=shutil.ignore_patterns(".git", "__pycache__"))

def collect(manifest, profiles, destination, workspace, pins=None):
    destination.mkdir(parents=True, exist_ok=True)
    report = {"sources": {}, "skills": {}, "duplicates": []}
    for source in manifest["skillSources"]:
        if source["profile"] not in profiles:
            continue
        sid = source["id"]
        checkout = workspace / sid
        subprocess.run(["git", "clone", "--depth", "1", "--no-tags", "--", source["url"], str(checkout)], check=True)
        if pins is not None:
            expected = pins.get(sid)
            if not expected or not re.fullmatch(r"[0-9a-f]{40}", expected):
                raise ValueError(f"No valid locked commit for {sid}")
            if git("-C", checkout, "rev-parse", "HEAD") != expected:
                subprocess.run(["git", "-C", str(checkout), "fetch", "--depth", "1", "origin", expected], check=True)
                subprocess.run(["git", "-C", str(checkout), "checkout", "--detach", expected], check=True)
        commit = git("-C", checkout, "rev-parse", "HEAD")
        wanted = set(source["select"])
        found = set()
        for folder in skills_at(checkout / source["root"]):
            name = folder.name
            if "*" not in wanted and name not in wanted:
                continue
            rel = folder.relative_to(checkout).as_posix()
            found.add(name)
            if name in report["skills"]:
                report["duplicates"].append({"id": name, "kept": report["skills"][name]["source"], "skipped": sid, "path": rel})
                continue
            copy_skill(folder, destination / name, checkout)
            report["skills"][name] = {"source": sid, "path": rel, "commit": commit}
        if not found or ("*" not in wanted and not wanted.issubset(found)):
            raise ValueError(f"Missing upstream skills in {sid}: {sorted(wanted - found)}")
        report["sources"][sid] = {"url": source["url"], "commit": commit, "discovered": len(found)}
    return report

def config_for(plugins, mcp):
    config = read_json(ROOT / "opencode.json")
    if "orchestrator" in plugins and "superpowers" in plugins:
        raise ValueError("Select one orchestration workflow: orchestrator OR superpowers.")
    config["plugins"] = [MANIFEST["plugins"][p]["package"] for p in plugins]
    # Omit inactive servers, rather than start them with missing credentials.
    for name in mcp:
        server = MANIFEST["mcp"][name]
        if name == "github" and not os.environ.get("GITHUB_TOKEN"):
            raise ValueError("Set GITHUB_TOKEN in the process environment before enabling GitHub MCP.")
        config["mcp"]["servers"][name] = dict(server)
    return config

def validate(stage):
    config = read_json(stage / "opencode.json")
    if set(config) & {"provider", "providers", "model", "small_model", "disabled_providers", "enabled_providers", "plugin", "permission"}:
        raise ValueError("Non-neutral or V1 configuration")
    if not isinstance(config.get("plugins"), list) or not isinstance(config["mcp"]["servers"], dict):
        raise ValueError("Invalid V2 config shape")
    lock = read_json(stage / "sources.lock.json")
    for name in lock["skills"]:
        if not (stage / "skills" / name / "SKILL.md").is_file():
            raise ValueError(f"Missing installed skill: {name}")
    for folder in ("agents", "commands", "context"):
        if not (stage / folder).is_dir():
            raise ValueError(f"Missing component: {folder}")

def backup_name(target):
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return target.with_name(target.name + ".backup." + stamp)

def install(args, target):
    if target.is_symlink():
        raise ValueError("Refusing a symlinked target.")
    existing = target.exists()
    if existing and not (target / MARKER).is_file() and not args.replace:
        raise ValueError("Target already exists and is not managed. Use --replace only after reviewing the backup implications.")
    config = config_for(args.plugins, args.mcp)
    profiles = sorted(set(args.profiles) | {"core"}) if not args.no_upstream else []
    pins = None
    if args.locked:
        if not existing:
            raise ValueError("--locked needs an existing sources.lock.json")
        pins = {k: v["commit"] for k, v in read_json(target / "sources.lock.json")["sources"].items()}
    print("Target:", target)
    print("Profiles:", profiles, "Plugins:", args.plugins, "MCP:", args.mcp)
    if args.dry_run:
        print("Dry-run: no downloads, execution, or file changes.")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    # Stage on the target filesystem; existing files are untouched until verified.
    with tempfile.TemporaryDirectory(prefix=".raidan-stage-", dir=target.parent) as temp:
        work = Path(temp)
        stage = work / "profile"
        stage.mkdir()
        for folder in ("agents", "commands", "context"):
            shutil.copytree(ROOT / folder, stage / folder)
        if "orchestrator" in args.plugins:
            (stage / "agents" / "raidan-commander.md").unlink()
            (stage / "commands" / "raidan-mission.md").unlink()
        config["instructions"] = ["context/engineering.md"] if args.global_scope else [".opencode/context/engineering.md"]
        # Global instructions use an absolute portable resolved path.
        if args.global_scope:
            config["instructions"] = [(target / "context" / "engineering.md").as_posix()]
        write_json(stage / "opencode.json", config)
        (stage / "skills").mkdir()
        lock = collect(MANIFEST, profiles, stage / "skills", work, pins)
        write_json(stage / "sources.lock.json", lock)
        write_json(stage / MARKER, {"version": 3, "profiles": profiles, "plugins": args.plugins, "mcp": args.mcp})
        validate(stage)
        backup = None
        if existing:
            backup = backup_name(target)
            target.rename(backup)
        try:
            stage.rename(target)
        except BaseException:
            if backup and not target.exists():
                backup.rename(target)
            raise
    print("Installed:", len(lock["skills"]), "skills;", len(lock["duplicates"]), "deduplicated entries.")
    if backup:
        print("Previous directory preserved at:", backup)
    print("Run doctor, restart OpenCode, and select your own provider/model in OpenCode.")

def doctor(target):
    if not (target / MARKER).is_file():
        raise ValueError(f"Managed profile not found: {target}")
    validate(target)
    lock = read_json(target / "sources.lock.json")
    print("Profile OK (static checks):", target, "|", len(lock["skills"]), "skills")
    for source, info in lock["sources"].items():
        print(source, info["commit"], info["discovered"])
    executable = shutil.which("opencode")
    if executable:
        print(subprocess.check_output([executable, "--version"], text=True, errors="replace").strip())
    else:
        print("WARNING: opencode executable not found on PATH.")
    print("Runtime verification still required: opencode debug config; opencode plugin list; opencode mcp list.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "doctor", "uninstall"], nargs="?", default="install")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--global", dest="global_scope", action="store_true")
    scope.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--profiles", nargs="+", choices=["core", "cloud", "nvidia"], default=["core"])
    parser.add_argument("--plugins", nargs="+", choices=sorted(MANIFEST["plugins"]), default=[])
    parser.add_argument("--mcp", nargs="+", choices=sorted(MANIFEST["mcp"]), default=[])
    parser.add_argument("--replace", action="store_true", help="Back up and replace an existing unmanaged configuration directory.")
    parser.add_argument("--locked", action="store_true", help="Reinstall using previous source commits instead of current upstream HEAD.")
    parser.add_argument("--no-upstream", action="store_true", help="Native agents and commands only, useful for isolated testing.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    target = (Path.home() / ".config" / "opencode") if args.global_scope else (args.project.resolve() / ".opencode")
    if args.action == "install":
        install(args, target)
    elif args.action == "doctor":
        doctor(target)
    else:
        if target.is_symlink() or not (target / MARKER).is_file():
            raise ValueError("Refusing to remove unmanaged directory.")
        backup = backup_name(target)
        print("Move managed profile to:", backup)
        if not args.dry_run:
            target.rename(backup)

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"ERROR: {exc}")
