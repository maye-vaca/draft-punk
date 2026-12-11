"""Verify and install Draft-punk into an approved project, without overwriting files."""

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys


ROOT = Path(__file__).resolve().parent
SKILLS = ("architectural-detailing", "drawing-revision")


def digest(content):
    return sha256(content).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def relative_path(value):
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise ValueError(f"Invalid package-relative path: {value!r}")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in ("", ".", "..") for part in value.split("/")):
        raise ValueError(f"Invalid package-relative path: {value!r}")
    return Path(*path.parts)


def check_path(path):
    """Refuse symlinks/junctions and non-directory ancestors, without following them."""
    for candidate in (*reversed(path.parents), path):
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        ):
            raise ValueError(f"Links/reparse points are unsupported: {candidate}")
        if candidate != path and not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"Parent is not a directory: {candidate}")


def package_files(root):
    for path in root.iterdir():
        # Git metadata and Python caches are not distributable inputs.
        if path.name in (".git", "__pycache__") or path.suffix == ".pyc":
            continue
        check_path(path)
        if path.is_dir():
            yield from package_files(path)
        elif path.is_file():
            yield path
        else:
            raise ValueError(f"Unsupported package entry: {path}")


def verified_package(root):
    root = Path(root).absolute()
    check_path(root)
    inventory_path = root / "file-hashes.json"
    check_path(inventory_path)
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    if not isinstance(inventory, dict) or not inventory:
        raise ValueError("A qualified package with file-hashes.json is required")
    content = {}
    names = set()
    for name, expected in inventory.items():
        relative = relative_path(name)
        if name == "file-hashes.json" or any(
            part in (".git", "__pycache__") for part in relative.parts
        ):
            raise ValueError(f"Invalid inventory entry: {name}")
        if name.casefold() in names:
            raise ValueError(f"Case-colliding inventory entry: {name}")
        names.add(name.casefold())
        path = root / relative
        check_path(path)
        if not isinstance(expected, str) or re.fullmatch(r"[a-f0-9]{64}", expected) is None:
            raise ValueError(f"Invalid file hash: {name}")
        value = path.read_bytes()
        if digest(value) != expected:
            raise ValueError(f"Package integrity check failed: {name}")
        content[name] = value
    actual = {path.relative_to(root).as_posix() for path in package_files(root)}
    if actual != set(content) | {"file-hashes.json"}:
        raise ValueError("Package contains unlisted or missing files; use a clean release extraction")
    manifest = json.loads(content["toolkit.json"])
    if (manifest.get("schema_version") != 1 or manifest.get("name") != "draft-punk"
            or manifest.get("skills") != list(SKILLS)
            or manifest.get("version") != content["VERSION"].decode("utf-8").strip()):
        raise ValueError("Invalid toolkit metadata or VERSION disagreement")
    return manifest, content


def plan_install(root, destination, host="copilot"):
    root = Path(root).absolute()
    manifest, content = verified_package(root)
    destination = Path(destination).expanduser().absolute()
    check_path(destination)
    if destination.exists() and not destination.is_dir():
        raise ValueError("Destination must be a project directory")
    # Installing into the package would invalidate its immutable inventory.
    if destination == root or destination.is_relative_to(root):
        raise ValueError("Install into a separate project, not inside the release package")
    if host != "copilot":
        raise ValueError("Only the Copilot project-local adapter is packaged; other hosts use manual reading")
    config = manifest["hosts"][host]
    skill_base = relative_path(config["skills_destination"])
    profile = relative_path(config["profile_destination"])
    if skill_base != Path(".github") / "skills" or profile != (
        Path(".github") / "agents" / "draft-punk.agent.md"
    ):
        raise ValueError("Unexpected adapter destinations")
    plan = {}
    reserved = [skill_base / name for name in SKILLS] + [Path(".draft-punk")]
    for skill in SKILLS:
        prefix = skill + "/"
        selected = {skill_base / skill / relative_path(name[len(prefix):]): value
                    for name, value in content.items() if name.startswith(prefix)}
        if skill_base / skill / "SKILL.md" not in selected:
            raise ValueError(f"Package is missing the complete skill: {skill}")
        plan.update(selected)
        for notice in ("LICENSE", "THIRD_PARTY_NOTICES"):
            plan[skill_base / skill / notice] = content[notice]
    plan[profile] = content[relative_path(config["profile_template"]).as_posix()]
    for name in ("LICENSE", "THIRD_PARTY_NOTICES", "requirements.txt", "toolkit.json",
                 "VERSION", "HUMAN_ACCEPTANCE.md"):
        plan[Path(".draft-punk") / name] = content[name]
    for name in ("SHARED_SOURCE.json", "shared-foundation.patch"):
        plan[skill_base / "drawing-revision" / name] = content[name]
    receipt = Path(".draft-punk") / "installation.json"
    plan[receipt] = json_bytes({
        "schema_version": 1, "name": manifest["name"], "version": manifest["version"],
        "host": host, "status": "files-installed-not-native-acceptance",
        "profile": profile.as_posix(), "skills": list(SKILLS),
        "package_inventory_sha256": digest((root / "file-hashes.json").read_bytes()),
        "files_sha256": {name.as_posix(): digest(value) for name, value in plan.items()},
        "dependencies_installed": False, "host_settings_changed": False,
        "professional_approval": False,
    })
    for relative in (*reserved, *plan):
        target = destination / relative
        check_path(target)
        if target.exists():
            raise FileExistsError(f"Installation conflict; nothing overwritten: {target}")
    return destination, reserved, plan, manifest


def install(root, destination, host="copilot", dry_run=False):
    destination, reserved, plan, manifest = plan_install(root, destination, host)
    result = {
        "status": "dry-run", "name": manifest["name"], "version": manifest["version"],
        "host": host, "destination": str(destination),
        "files": [name.as_posix() for name in sorted(plan)],
        "dependencies_installed": False, "host_settings_changed": False,
        "native_discovery_verified": False, "professional_approval": False,
    }
    if dry_run:
        return result
    try:
        check_path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        for relative in reserved:
            check_path(destination / relative)
            (destination / relative).parent.mkdir(parents=True, exist_ok=True)
            (destination / relative).mkdir()
        for relative, value in plan.items():
            target = destination / relative
            check_path(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(value)
            if digest(target.read_bytes()) != digest(value):
                raise OSError(f"Installed file verification failed: {target}")
    except (OSError, ValueError) as error:
        raise OSError(
            f"Installation failed; partial files may remain at {destination}. "
            f"Inspect before retrying; no prior files were intentionally overwritten. Cause: {error}"
        ) from error
    result["status"] = "installed"
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, required=True,
                        help="Approved project folder, not global host configuration")
    parser.add_argument("--host", choices=("copilot",), default="copilot")
    parser.add_argument("--dry-run", action="store_true", help="Verify and plan without creating files")
    args = parser.parse_args(argv)
    try:
        result = install(ROOT, args.destination, args.host, args.dry_run)
    except (OSError, ValueError, KeyError) as error:
        print(f"Draft-punk installation refused: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
