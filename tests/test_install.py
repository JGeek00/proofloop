import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class Instalacion(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.home = Path(area.name)
        self.script = Path(__file__).resolve().parents[1] / "install.py"
        self.guide = self.home / ".pi/agent/AGENTS.md"
        self.guide.parent.mkdir(parents=True)
        self.guide.write_text("Mis reglas\n")

    def installer(self, *args, ok=True):
        result = subprocess.run(
            [sys.executable, str(self.script), *args],
            env={**os.environ, "HOME": str(self.home)},
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)

    def test_instalacion_repetida_y_retirada(self):
        self.installer()
        self.installer()
        self.assertEqual(
            self.guide.read_text().count("proofloop:inicio"), 1
        )
        self.assertEqual(len(list(self.home.glob(".agents/skills/*/SKILL.md"))), 10)
        self.assertEqual(len(list(self.home.glob(".claude/skills/*/SKILL.md"))), 10)
        self.assertTrue(os.access(self.home / ".local/bin/proofloop", os.X_OK))
        self.installer("--remove")
        self.assertEqual(self.guide.read_text(), "Mis reglas\n")
        self.assertFalse((self.home / ".local/bin/proofloop").is_symlink())

    def test_no_pisar_skill_ajena(self):
        path = self.home / ".agents/skills/proofloop-ui"
        path.mkdir(parents=True)
        self.installer(ok=False)
        self.assertTrue(path.is_dir())
        self.assertEqual(self.guide.read_text(), "Mis reglas\n")
