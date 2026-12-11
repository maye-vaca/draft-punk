import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SOURCE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("draft_punk_installer", SOURCE / "install.py")
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.package = self.root / "release"
        self.package.mkdir()
        names = ["install.py", "toolkit.json", "VERSION", "LICENSE", "THIRD_PARTY_NOTICES",
                 "requirements.txt", "HUMAN_ACCEPTANCE.md", "README.md",
                 "adapters/copilot/draft-punk.agent.md"]
        for skill in installer.SKILLS:
            names.extend(path.relative_to(SOURCE).as_posix()
                         for path in (SOURCE / skill).rglob("*")
                         if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc")
        for name in names:
            target = self.package / installer.relative_path(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((SOURCE / installer.relative_path(name)).read_bytes())
        (self.package / "SHARED_SOURCE.json").write_text('{"scope":"installer fixture only"}\n')
        (self.package / "shared-foundation.patch").write_text("Installer fixture; no runtime qualification\n")
        self.refresh_inventory()
        self.destination = self.root / "my drawing project"

    def refresh_inventory(self):
        content = {path.relative_to(self.package).as_posix(): installer.digest(path.read_bytes())
                   for path in self.package.rglob("*")
                   if path.is_file() and path.name != "file-hashes.json"}
        (self.package / "file-hashes.json").write_bytes(installer.json_bytes(content))

    def tearDown(self):
        self.temporary.cleanup()

    def test_dry_run_does_not_create_destination_and_real_install_is_complete(self):
        planned = installer.install(self.package, self.destination, dry_run=True)
        self.assertEqual(planned["status"], "dry-run")
        self.assertFalse(self.destination.exists())
        self.destination.mkdir()
        existing = self.destination / "user-drawing.pdf"
        existing.write_bytes(b"untouched user design")
        result = installer.install(self.package, self.destination)
        self.assertEqual(result["status"], "installed")
        self.assertEqual(existing.read_bytes(), b"untouched user design")
        self.assertFalse(result["dependencies_installed"])
        self.assertFalse(result["host_settings_changed"])
        self.assertFalse(result["native_discovery_verified"])
        receipt = json.loads((self.destination / ".draft-punk" / "installation.json").read_bytes())
        self.assertEqual(receipt["version"], (self.package / "VERSION").read_text().strip())
        self.assertFalse(receipt["professional_approval"])
        for name, expected in receipt["files_sha256"].items():
            self.assertEqual(installer.digest(
                (self.destination / installer.relative_path(name)).read_bytes()), expected, name)
        for skill in installer.SKILLS:
            for path in (self.package / skill).rglob("*"):
                if path.is_file():
                    installed = self.destination / ".github" / "skills" / path.relative_to(self.package)
                    self.assertEqual(path.read_bytes(), installed.read_bytes())
        profile = self.destination / ".github" / "agents" / "draft-punk.agent.md"
        self.assertIn("name: draft-punk", profile.read_text())
        self.assertFalse((self.destination / ".github" / "agents" / "architecture-detailer.agent.md").exists())

    def test_all_conflicts_are_preflighted_without_any_new_files(self):
        for relative in (
                ".github/skills/architectural-detailing",
                ".github/skills/drawing-revision",
                ".github/agents/draft-punk.agent.md",
                ".draft-punk"):
            with self.subTest(relative=relative):
                destination = self.root / ("conflict-" + relative.replace("/", "-"))
                target = destination / installer.relative_path(relative)
                target.parent.mkdir(parents=True)
                target.write_bytes(b"existing customization")
                before = {p.relative_to(destination).as_posix(): p.read_bytes()
                          for p in destination.rglob("*") if p.is_file()}
                before_paths = {p.relative_to(destination) for p in destination.rglob("*")}
                with self.assertRaises(FileExistsError):
                    installer.install(self.package, destination)
                after = {p.relative_to(destination).as_posix(): p.read_bytes()
                         for p in destination.rglob("*") if p.is_file()}
                self.assertEqual(before, after)
                self.assertEqual(before_paths, {p.relative_to(destination) for p in destination.rglob("*")})

    def test_identical_reinstall_is_refused_and_unrelated_host_profile_survives(self):
        unrelated = self.destination / ".github" / "agents" / "cad-designer.agent.md"
        unrelated.parent.mkdir(parents=True)
        unrelated.write_bytes(b"Solid-sidekick profile")
        installer.install(self.package, self.destination)
        with self.assertRaises(FileExistsError):
            installer.install(self.package, self.destination)
        self.assertEqual(unrelated.read_bytes(), b"Solid-sidekick profile")

    def test_tampered_unlisted_or_incomplete_packages_never_create_destination(self):
        path = self.package / "drawing-revision" / "SKILL.md"
        original = path.read_bytes()
        path.write_bytes(original + b"\ntamper\n")
        with self.assertRaisesRegex(ValueError, "integrity"):
            installer.install(self.package, self.destination)
        path.write_bytes(original)
        extra = self.package / "private-notes.txt"
        extra.write_text("not distributable")
        with self.assertRaisesRegex(ValueError, "unlisted"):
            installer.install(self.package, self.destination)
        extra.unlink()
        path.unlink()
        with self.assertRaises(OSError):
            installer.install(self.package, self.destination)
        self.assertFalse(self.destination.exists())

    def test_package_paths_hashes_and_metadata_are_validated(self):
        inventory_path = self.package / "file-hashes.json"
        original = inventory_path.read_bytes()
        for name in ("../escape", "/absolute", "C:/escape", "a\\b", "a/../b", "a//b"):
            with self.subTest(name=name):
                inventory_path.write_bytes(installer.json_bytes({name: "0" * 64}))
                with self.assertRaisesRegex(ValueError, "relative path"):
                    installer.install(self.package, self.destination)
        inventory_path.write_bytes(original)
        inventory = json.loads(original)
        inventory["README.md"] = "x" * 64
        inventory_path.write_bytes(installer.json_bytes(inventory))
        with self.assertRaisesRegex(ValueError, "Invalid file hash"):
            installer.install(self.package, self.destination)
        inventory_path.write_bytes(original)
        (self.package / "VERSION").write_text("wrong-version\n")
        self.refresh_inventory()
        with self.assertRaisesRegex(ValueError, "VERSION"):
            installer.install(self.package, self.destination)
        self.assertFalse(self.destination.exists())

    def test_git_checkout_metadata_is_ignored_but_release_contents_are_not(self):
        git = self.package / ".git"
        git.mkdir()
        (git / "config").write_text("local-only metadata")
        cache = self.package / "__pycache__"
        cache.mkdir()
        (cache / "install.pyc").write_bytes(b"cache")
        installer.install(self.package, self.destination)
        self.assertFalse((self.destination / ".git").exists())
        self.assertFalse((self.destination / "__pycache__").exists())
        self.assertEqual((git / "config").read_text(), "local-only metadata")

    def test_links_are_refused_without_writing_through_them(self):
        outside = self.root / "outside"
        outside.mkdir()
        link = self.root / "linked-workspace"
        if sys.platform == "win32":
            result = subprocess.run(
                ["cmd.exe", "/c", "mklink", "/J", str(link), str(outside)],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            link.symlink_to(outside, target_is_directory=True)
        try:
            with self.assertRaisesRegex(ValueError, "reparse"):
                installer.install(self.package, link / "project")
            self.assertEqual(list(outside.iterdir()), [])
        finally:
            if sys.platform == "win32":
                link.rmdir()
            else:
                link.unlink()

    def test_partial_io_failure_is_explicit_and_never_reported_as_success(self):
        open_file = Path.open

        def fail_receipt(path, *args, **kwargs):
            if path.name == "installation.json" and args and args[0] == "xb":
                raise OSError("Synthetic disk failure")
            return open_file(path, *args, **kwargs)

        with patch.object(Path, "open", fail_receipt):
            with self.assertRaisesRegex(OSError, "partial files may remain"):
                installer.install(self.package, self.destination)
        self.assertTrue((self.destination / ".github" / "agents" / "draft-punk.agent.md").is_file())
        self.assertFalse((self.destination / ".draft-punk" / "installation.json").exists())
        with self.assertRaises(FileExistsError):
            installer.install(self.package, self.destination)

    def test_cli_runs_without_site_packages_and_conflicts_exit_nonzero(self):
        command = [sys.executable, "-I", "-S", str(self.package / "install.py"),
                   "--destination", str(self.destination)]
        result = subprocess.run(command + ["--dry-run"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "dry-run")
        self.assertFalse(self.destination.exists())
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Installation conflict", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_install_inside_release_is_refused(self):
        with self.assertRaisesRegex(ValueError, "separate project"):
            installer.install(self.package, self.package / "project")
        self.assertFalse((self.package / "project").exists())


if __name__ == "__main__":
    unittest.main()
