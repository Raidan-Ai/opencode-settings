import argparse
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("installer", Path(__file__).resolve().parents[1] / "install.py")
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)

class TestInstaller(unittest.TestCase):
    def test_provider_neutral(self):
        cfg = installer.config_for([], [])
        self.assertFalse(set(cfg) & {"provider", "providers", "model", "small_model", "plugin", "permission"})
        self.assertEqual(cfg["mcp"]["servers"], {})
    def test_orchestrator_exclusion(self):
        with self.assertRaises(ValueError):
            installer.config_for(["superpowers","orchestrator"], [])
    def test_skill_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "example"
            folder.mkdir()
            (folder / "SKILL.md").write_text("---\nname: Example\ndescription: test skill\n---\nBody\n")
            self.assertEqual(list(installer.skills_at(root)), [folder])
    def test_local_install_backup_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / ".opencode"
            args = argparse.Namespace(plugins=[],mcp=[],profiles=["core"],no_upstream=True,locked=False,replace=False,dry_run=True,global_scope=False)
            installer.install(args,target)
            self.assertFalse(target.exists())
            args.dry_run=False
            installer.install(args,target)
            installer.validate(target)
            (target / "custom.txt").write_text("keep me")
            installer.install(args,target)
            backups = list(target.parent.glob(".opencode.backup.*"))
            self.assertEqual(len(backups),1)
            self.assertEqual((backups[0]/"custom.txt").read_text(),"keep me")
    def test_refuse_unmanaged(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            args = argparse.Namespace(replace=False)
            with self.assertRaises(ValueError):
                installer.install(args,target)

if __name__ == "__main__":
    unittest.main()
