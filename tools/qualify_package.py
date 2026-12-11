"""Build and qualify a new, uninstalled, repository-root Draft-punk prerelease."""

import argparse
from datetime import datetime, timezone
import difflib
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def files(root):
    return sorted(path for path in root.rglob("*")
                  if path.is_file() and "__pycache__" not in path.parts
                  and path.suffix != ".pyc")


def check_portable_text(bundle, roots):
    markers = set()
    for root in roots:
        for value in (str(root), root.as_posix()):
            markers.update((value.casefold(), json.dumps(value)[1:-1].casefold()))
    for path in files(bundle):
        if path.suffix in (".py", ".md", ".cjs", ".json", ".txt", ".html"):
            text = path.read_text(encoding="utf-8").casefold()
            if any(marker in text for marker in markers):
                raise ValueError(f"Package leaks an originating filesystem path: {path.relative_to(bundle)}")


def install_smoke(bundle, directory):
    """Exercise full packaged installation in isolation, never in a user's workspace."""
    project = directory / "installed-workspace"
    dry = json.loads(execute([bundle / "install.py", "--destination", project, "--dry-run"], bundle).stdout)
    if dry["status"] != "dry-run" or project.exists():
        raise ValueError("Installer dry run wrote to the destination")
    installed = json.loads(execute([bundle / "install.py", "--destination", project], bundle).stdout)
    if installed["status"] != "installed" or installed["dependencies_installed"]:
        raise ValueError("Installer did not preserve its installation contract")
    receipt = json.loads((project / ".draft-punk" / "installation.json").read_text(encoding="utf-8"))
    for relative, expected in receipt["files_sha256"].items():
        if digest(project / relative) != expected:
            raise ValueError(f"Installed file hash differs: {relative}")
    cli = project / ".github" / "skills" / "drawing-revision" / "scripts" / "drawing_revision.py"
    examples = bundle / "examples"
    study = directory / "installed-pdf-study"
    execute([cli, "init", examples / "source.pdf", study, "--brief", examples / "brief.json",
             "--coordination", examples / "coordination.json"], directory)
    execute([study / "runtime" / "drawing_revision.py", "revise", study,
             "--proposal", examples / "proposal.json"], directory)
    pdf_result = json.loads(execute(
        [study / "runtime" / "drawing_revision.py", "verify", study,
         "--revision", "markup-01", "--include-packet"], directory).stdout)
    execute([study / "runtime" / "drawing_revision.py", "workspace", "init", study], directory)
    workspace_result = json.loads(execute(
        [study / "runtime" / "drawing_revision.py", "workspace", "render", study,
         "--output", study / "workspace.html"], directory).stdout)
    workspace_html = (study / "workspace.html").read_text(encoding="utf-8")
    workspace_payload = json.loads(
        workspace_html.split('<script id="workspace-data" type="application/json">', 1)[1]
        .split("</script>", 1)[0])
    extracted = workspace_payload["pages"][0]["text_layer"]["items"][0]
    workspace_cli = study / "runtime" / "drawing_revision.py"
    response_path = directory / "reviewer-response.json"
    execute([workspace_cli, "workspace", "export", study, "--output", response_path], directory)
    response = json.loads(response_path.read_text(encoding="utf-8"))
    response["state"]["evidence"] = [{
        **extracted, "id": "installed-pdf-excerpt", "method": "pdf-text",
        "source": "Unverified synthetic installed PDF text layer"}]
    response["state"]["issues"] = [{
        "id": "installed-review", "anchor": {"page": 1, "rect_pt": [10, 10, 30, 40],
                                            "frame": "crop-lower-left-pt"},
        "question": "Synthetic installed reviewer response", "status": "open", "blocking": False,
        "response": "", "resolution": "", "dependencies": []}]
    write_json(response_path, response)
    merge_path = directory / "merge-preview.json"
    merge_preview = json.loads(execute(
        [workspace_cli, "workspace", "reconcile", study, "--input", response_path,
         "--output", merge_path, "--review-output", directory / "merge-review.html"],
        directory).stdout)
    merge_result = json.loads(execute(
        [workspace_cli, "workspace", "merge", study, "--input", merge_path,
         "--expected-head", merge_preview["expected_head_sha256"]], directory).stdout)
    if merge_result["status"] != "merged":
        raise ValueError("Installed runtime did not reconcile the synthetic response")
    captured_path = directory / "captured-evidence.json"
    execute([workspace_cli, "workspace", "export", study, "--output", captured_path], directory)
    captured = json.loads(captured_path.read_text(encoding="utf-8"))["state"]
    if captured["evidence"] != response["state"]["evidence"] or captured["facts"]:
        raise ValueError("Installed runtime lost text evidence or implicitly created a fact")
    svg_study = directory / "installed-svg-study"
    execute([cli, "svg", "init", examples / "svg" / "source.svg", svg_study,
             "--brief", examples / "svg" / "brief.json", "--contract", examples / "svg" / "contract.json"],
            directory)
    execute([svg_study / "runtime" / "drawing_revision.py", "svg", "revise", svg_study,
             "--proposal", examples / "svg" / "proposal.json"], directory)
    svg_result = json.loads(execute(
        [svg_study / "runtime" / "drawing_revision.py", "svg", "verify", svg_study,
         "--revision", "markup-01", "--include-packet"], directory).stdout)
    return {"status": "passed", "installed_files_verified": len(receipt["files_sha256"]),
            "dry_run_no_writes": True, "pdf_runtime": pdf_result["status"],
            "svg_runtime": svg_result["status"], "workspace": workspace_result["status"],
            "reviewer_response": merge_result["status"],
            "selectable_pdf_evidence": "captured-and-imported-without-fact-confirmation",
            "native_discovery_verified": False,
            "scope": "Temporary synthetic workspace only; not a user installation"}


def execute(arguments, cwd):
    environment = dict(os.environ)
    environment.pop("PYTHONPATH", None)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run([sys.executable, *map(str, arguments)], cwd=cwd,
                            env=environment, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"Command failed: {arguments}\n{result.stdout}\n{result.stderr}")
    return result


def qualified_shared_patch(name, original):
    replacements = {
        "revision.py": (
            ("for decision_id, decision in value.items():",
             "for decision_id, decision in sorted(value.items()):"),
            ("for name, retirement in retired.items():",
             "for name, retirement in sorted(retired.items(), key=lambda item: str(item[0])):"),
            ("for name, value in (updates or {}).items():",
             "for name, value in sorted((updates or {}).items(), key=lambda item: str(item[0])):")),
        "checkpoint.py": (
            ('"""Render two comparable 2D interpretations without building or changing CAD geometry."""',
             '"""Render two or four comparable 2D interpretations without changing CAD geometry."""'),
            ('len(options) == 2, "Provide exactly two lightweight alternatives"',
             'len(options) in (2, 4), "Provide two or four lightweight alternatives"'),
            ('zip(options, ("A", "B"))', 'zip(options, ("A", "B", "C", "D"))'),
            ('"Alternatives must be A and B with title, material, voids and labels"',
             '"Alternatives must be labeled A/B or A/B/C/D in order, with title, material, voids and labels"'),
            ('main{display:flex;gap:24px}',
             'main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px}'),
            ('section{flex:1;min-width:0}h2{height:3em}svg{width:100%;height:auto;background:#fafafa;border:1px solid #ccc}',
             'section{min-width:0;display:grid;grid-template-rows:subgrid;grid-row:span 2}'
             'h2{margin:0;overflow-wrap:anywhere}svg{display:block;box-sizing:border-box;width:100%;height:auto;background:#fafafa;border:1px solid #ccc}'),
            ('text{font-family:Arial,sans-serif}</style><body>',
             'text{font-family:Arial,sans-serif}@media(max-width:650px){main{grid-template-columns:1fr}}</style><body>'),
            ('Fixed in both alternatives', 'Fixed in all alternatives'),
            ("'<p>Choose A or B in the host conversation.",
             """f'<p>Choose {"A or B" if len(options) == 2 else "A, B, C or D"} in the host conversation.""")),
    }
    for before, after in replacements.get(name, ()):
        if original.count(before) != 1:
            raise ValueError(f"Shared origin changed; qualify patch explicitly: {name}")
        original = original.replace(before, after)
    return original


def qualify(destination, shared_source):
    source = Path(__file__).resolve().parents[1]
    destination = destination.resolve()
    if destination.exists() or destination.is_relative_to(source):
        raise ValueError("Choose a new output directory outside the source bundle")
    destination.mkdir(parents=True)
    bundle = destination / "draft-punk"
    shutil.copytree(source, bundle, ignore=shutil.ignore_patterns(
        ".git", ".venv", "__pycache__", "*.pyc", "examples", "qualification.json",
        "SHARED_SOURCE.json", "shared-foundation.patch", "file-hashes.json",
        "test-results.txt", "browser-results.json", "svg-browser-results.json",
        "installer-results.json"))
    metadata = json.loads((bundle / "toolkit.json").read_text(encoding="utf-8"))
    release_version = (bundle / "VERSION").read_text(encoding="utf-8").strip()
    if metadata["name"] != "draft-punk" or metadata["version"] != release_version:
        raise ValueError("Draft-punk metadata and VERSION disagree")
    shared = bundle / "drawing-revision" / "scripts" / "archkit" / "shared"
    provenance = {}
    patch = []
    for name in ("revision.py", "checkpoint.py", "LICENSE"):
        origin_path = (Path("LICENSE") if name == "LICENSE" else
                       Path("cad-design") / "scripts" / "foundation" / "cadkit" / name)
        original, copied = shared_source / origin_path, shared / name
        if qualified_shared_patch(name, original.read_text(encoding="utf-8")) != copied.read_text(encoding="utf-8"):
            raise ValueError(f"Shared alpha.5 file has an unqualified change: {name}")
        patch.extend(difflib.unified_diff(
            original.read_text(encoding="utf-8").splitlines(keepends=True),
            copied.read_text(encoding="utf-8").splitlines(keepends=True),
            fromfile="alpha.5/" + origin_path.as_posix(),
            tofile=copied.relative_to(bundle).as_posix()))
        provenance[name] = {
            "source_sha256": digest(original), "bundled_sha256": digest(copied),
            "copy_mode": "unchanged" if original.read_bytes() == copied.read_bytes() else "qualified-patch",
            "origin_path": origin_path.as_posix(),
            "bundled_path": copied.relative_to(bundle).as_posix(),
        }
    write_json(bundle / "SHARED_SOURCE.json", {
        "origin": "Mechanical Design Toolkit 0.1.0-alpha.5",
        "copy_mode": "scoped deterministic-replay, four-choice and responsive-heading patches",
        "patch": "shared-foundation.patch", "files": provenance,
    })
    (bundle / "shared-foundation.patch").write_text("".join(patch), encoding="utf-8")
    tests = execute(["-m", "unittest", "discover", "-s", bundle / "tests", "-v"], bundle)
    (bundle / "test-results.txt").write_text(tests.stdout + tests.stderr, encoding="utf-8")
    sys.path.insert(0, str(bundle / "tests"))
    fixtures = runpy.run_path(str(bundle / "tests" / "test_phase_c.py"))
    drawing = fixtures["drawing"]
    if drawing.VERSION != release_version:
        raise ValueError("Runtime and release VERSION disagree")
    examples = bundle / "examples"
    examples.mkdir()
    checkpoint_fixtures = runpy.run_path(str(bundle / "tests" / "test_shared_replay.py"))
    (examples / "four-interpretations.html").write_text(
        checkpoint_fixtures["checkpoint"].render(checkpoint_fixtures["four_interpretations"]()),
        encoding="utf-8")
    (examples / "long-title-interpretations.html").write_text(
        checkpoint_fixtures["checkpoint"].render(checkpoint_fixtures["long_interpretations"]()),
        encoding="utf-8")
    source_pdf = examples / "source.pdf"
    fixtures["make_pdf"](source_pdf)
    drawing.write_json(examples / "brief.json", fixtures["coordinated_brief"]())
    drawing.write_json(examples / "coordination.json", fixtures["contract"]())
    cli = bundle / "drawing-revision" / "scripts" / "drawing_revision.py"
    project = examples / "checked-study"
    intake = json.loads(execute([cli, "intake", source_pdf], bundle).stdout)
    execute([cli, "init", source_pdf, project, "--brief", examples / "brief.json",
             "--coordination", examples / "coordination.json"], bundle)
    first_proposal = fixtures["coordinated_proposal"](project)
    first_proposal["brief_updates"] = {
        "open_decisions": ["First revision: structural support still requires professional review"],
        "deliverable": {**fixtures["coordinated_brief"]()["deliverable"],
                        "target": "First checked coordination markup; not an issued sheet"},
    }
    drawing.write_json(examples / "proposal.json", first_proposal)
    execute([project / "runtime" / "drawing_revision.py", "revise", project,
             "--proposal", examples / "proposal.json"], bundle)
    first = json.loads(execute([project / "runtime" / "drawing_revision.py",
                               "verify", project, "--revision", "markup-01"], bundle).stdout)
    second_proposal = fixtures["coordinated_proposal"](project, "markup-02", "markup-01", 50.8)
    second_proposal["brief_updates"] = {
        "open_decisions": ["Second revision: revised support and weather sealing require review"],
        "deliverable": {**fixtures["coordinated_brief"]()["deliverable"],
                        "target": "Second checked coordination markup; not an issued sheet"},
    }
    drawing.write_json(examples / "proposal-02.json", second_proposal)
    execute([project / "runtime" / "drawing_revision.py", "revise", project,
             "--proposal", examples / "proposal-02.json"], bundle)
    handoff = json.loads(execute([project / "runtime" / "drawing_revision.py", "verify", project,
                                "--revision", "markup-02", "--include-packet"], bundle).stdout)
    handoff["review_page"] = "revisions/markup-02/review.html"
    drawing.write_json(project / "handoff-02.json", handoff)
    workspace_fixtures = runpy.run_path(str(bundle / "tests" / "test_workbench.py"))
    workspace_fixtures["workspace_fixture"](project)
    merge_fixtures = runpy.run_path(str(bundle / "tests" / "test_workspace_merge.py"))
    reviewer_project = examples / "reviewer-study"
    execute([cli, "init", source_pdf, reviewer_project, "--brief", examples / "brief.json",
             "--coordination", examples / "coordination.json"], bundle)
    merge_fixtures["reviewer_fixture"](reviewer_project)
    with tempfile.TemporaryDirectory(prefix="architecture-relocation-") as directory:
        relocated = Path(directory) / "copied-study"
        shutil.copytree(project, relocated, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        relocated_check = json.loads(execute(
            [relocated / "runtime" / "drawing_revision.py", "verify", relocated,
             "--revision", "markup-02", "--output", Path(directory) / "regenerated"],
            relocated).stdout)
        if relocated_check["status"] != "verified-pending-review":
            raise ValueError("Relocated project did not independently verify")
    browser_run = subprocess.run(
        ["node", str(bundle / "tools" / "browser_check.cjs"), str(project)],
        capture_output=True, text=True, timeout=180)
    if browser_run.returncode:
        raise RuntimeError(f"Browser qualification failed:\n{browser_run.stdout}\n{browser_run.stderr}")
    browser = json.loads(browser_run.stdout)
    write_json(bundle / "browser-results.json", browser)
    svg_fixtures = runpy.run_path(str(bundle / "tests" / "test_svg_revision.py"))
    svg_examples = examples / "svg"
    svg_examples.mkdir()
    (svg_examples / "source.svg").write_bytes(svg_fixtures["concept_source"]())
    drawing.write_json(svg_examples / "brief.json", svg_fixtures["concept_brief"]())
    drawing.write_json(svg_examples / "contract.json", svg_fixtures["concept_contract"]())
    svg_project = examples / "checked-svg-study"
    execute([cli, "svg", "intake", svg_examples / "source.svg"], bundle)
    execute([cli, "svg", "init", svg_examples / "source.svg", svg_project,
             "--brief", svg_examples / "brief.json", "--contract", svg_examples / "contract.json"], bundle)
    for second in (False, True):
        proposal = svg_fixtures["concept_proposal"](svg_project, second)
        proposal_path = svg_examples / ("proposal-02.json" if second else "proposal.json")
        drawing.write_json(proposal_path, proposal)
        execute([svg_project / "runtime" / "drawing_revision.py", "svg", "revise",
                 svg_project, "--proposal", proposal_path], bundle)
    svg_handoff = json.loads(execute(
        [svg_project / "runtime" / "drawing_revision.py", "svg", "verify", svg_project,
         "--revision", "markup-02", "--include-packet"], bundle).stdout)
    svg_handoff["review_page"] = "revisions/markup-02/review.html"
    drawing.write_json(svg_project / "handoff-02.json", svg_handoff)
    with tempfile.TemporaryDirectory(prefix="architecture-svg-relocation-") as directory:
        relocated_svg = Path(directory) / "copied-svg-study"
        shutil.copytree(svg_project, relocated_svg, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        svg_relocated_check = json.loads(execute(
            [relocated_svg / "runtime" / "drawing_revision.py", "svg", "verify", relocated_svg,
             "--revision", "markup-02", "--output", Path(directory) / "regenerated", "--include-packet"],
            relocated_svg).stdout)
    svg_browser_run = subprocess.run(
        ["node", str(bundle / "tools" / "browser_check.cjs"), str(svg_project)],
        capture_output=True, text=True, timeout=180)
    if svg_browser_run.returncode:
        raise RuntimeError(f"SVG browser qualification failed:\n{svg_browser_run.stdout}\n{svg_browser_run.stderr}")
    svg_browser = json.loads(svg_browser_run.stdout)
    write_json(bundle / "svg-browser-results.json", svg_browser)
    qualification = {
        "name": "draft-punk", "version": drawing.VERSION,
        "status": "experimental-prerelease-automation-qualified-human-acceptance-pending",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(), "platform": platform.platform(),
        "architecture": platform.machine(), "environment": drawing.environment(),
        "regression_command": "python -m unittest discover -s tests -v",
        "regression_exit_code": tests.returncode, "regression_log": "test-results.txt",
        "example_pages": intake["page_count"],
        "cli_intake_init_revise_verify": first["status"],
        "copied_project_regeneration": relocated_check["status"],
        "shared_module_origin_and_patch_verified": True,
        "full_size_synthetic_sheet": "44x34 inches, all pages tiled at 300 DPI",
        "native_agent_loading": "not exercised or installed",
        "live_user_drawings": "not modified; fixtures are synthetic",
        "native_revit": "not implemented or qualified",
        "professional_acceptance": "not performed",
        "human_apply": "Offline browser button only; synthetic automated qualification is not user approval",
        "browser_review": browser,
        "svg": {"copied_project_regeneration": svg_relocated_check["status"],
                "browser_review": svg_browser,
                "scope": "One-sheet bounded NTS SVG subset only; not arbitrary SVG/HTML"},
        "semantic_checks": "Declared PDF/SVG bindings and supplied numeric or recorded review "
                           "requirements only; not independently verified code applicability",
    }
    write_json(bundle / "qualification.json", qualification)
    check_portable_text(bundle, (source, destination, shared_source))
    manifest = {path.relative_to(bundle).as_posix(): digest(path)
                for path in files(bundle) if path.name != "file-hashes.json"}
    write_json(bundle / "file-hashes.json", manifest)
    with tempfile.TemporaryDirectory(prefix="draft-punk-install-") as directory:
        installed = install_smoke(bundle, Path(directory))
    write_json(bundle / "installer-results.json", installed)
    qualification["installer"] = installed
    qualification["human_acceptance"] = {
        "status": "pending", "checklist": "HUMAN_ACCEPTANCE.md",
        "gates": ["fresh branded native use", "human Stage/Apply and presentation",
                  "actual source-drawing preservation", "architectural judgment",
                  "difficult constrained edit", "workspace save and independent handoff",
                  "alternatives and changed conditions", "independent response reconciliation",
                  "selectable text and manual fallback"],
    }
    write_json(bundle / "qualification.json", qualification)
    check_portable_text(bundle, (source, destination, shared_source))
    manifest = {path.relative_to(bundle).as_posix(): digest(path)
                for path in files(bundle) if path.name != "file-hashes.json"}
    write_json(bundle / "file-hashes.json", manifest)
    archive = destination / f"draft-punk-{drawing.VERSION}.zip"
    with ZipFile(archive, "x", ZIP_DEFLATED) as zipped:
        for path in files(bundle):
            zipped.write(path, path.relative_to(bundle).as_posix())
    with tempfile.TemporaryDirectory(prefix="architecture-package-") as directory:
        with ZipFile(archive) as zipped:
            zipped.extractall(directory)
        extracted = Path(directory)
        expected = set(manifest) | {"file-hashes.json"}
        if {path.relative_to(extracted).as_posix() for path in files(extracted)} != expected:
            raise ValueError("Archive inventory differs from manifest")
        for relative, expected_hash in manifest.items():
            if digest(extracted / relative) != expected_hash:
                raise ValueError(f"Archive hash differs: {relative}")
        extracted_project = extracted / "examples" / "checked-study"
        execute([extracted_project / "runtime" / "drawing_revision.py", "verify",
                 extracted_project, "--revision", "markup-02"], extracted_project)
        extracted_svg = extracted / "examples" / "checked-svg-study"
        execute([extracted_svg / "runtime" / "drawing_revision.py", "svg", "verify",
                 extracted_svg, "--revision", "markup-02", "--include-packet"], extracted_svg)
        # A repo-root extraction remains installable after git metadata is added.
        (extracted / ".git").mkdir()
        (extracted / ".git" / "config").write_text("Synthetic checkout marker\n", encoding="utf-8")
        with tempfile.TemporaryDirectory(prefix="draft-punk-extracted-install-") as install_dir:
            extracted_install = install_smoke(extracted, Path(install_dir))
    release = {
        "name": "draft-punk", "version": drawing.VERSION, "prerelease": True,
        "archive": archive.name, "sha256": digest(archive), "archive_bytes": archive.stat().st_size,
        "archive_layout": "repository-root; README.md at ZIP root",
        "archive_integrity_and_regeneration": "passed",
        "manifested_files": len(manifest), "extracted_checkout_install": extracted_install,
        "human_acceptance": qualification["human_acceptance"],
        "installed_into_user_project": False, "published": False,
    }
    write_json(destination / "release.json", release)
    print(json.dumps({**release, "archive": str(archive)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shared-source", type=Path, required=True)
    args = parser.parse_args()
    qualify(args.output, args.shared_source.resolve())
