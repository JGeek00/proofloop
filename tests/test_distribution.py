"""Public interfaces of the Proofloop distribution, isolated from the user's home."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
MAIN = SKILLS / "proofloop"
CLI = MAIN / "scripts/proofloop.py"
INSTALL = ROOT / "install.py"
ROLES = "triage research spec test implement acceptance review ui fix".split()
NAMES = {"proofloop"} | {"proofloop-" + role for role in ROLES}
PROVIDERS = (
    ".codex/AGENTS.md",
    ".pi/agent/AGENTS.md",
    ".claude/CLAUDE.md",
    ".config/opencode/AGENTS.md",
)
FACTS = dict(understood=True, local=True, single_area=True, low_risk=True)


class Distribution(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.home = Path(area.name).resolve()
        self.project = self.home / "sample project"
        self.project.mkdir()
        self.env = dict(os.environ, HOME=str(self.home))
        for key in ("DV_HOME", "PROOFLOOP_HOME", "PYTHONPATH", "PYTHONOPTIMIZE"):
            self.env.pop(key, None)
        self.command = [sys.executable, "-B", str(CLI)]

    def invoke(self, args, data=None, ok=True):
        proc = subprocess.run(
            args, cwd=self.project, env=self.env, input=json.dumps(data),
            text=True, capture_output=True, timeout=20,
        )
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual(proc.returncode == 0, ok, proc.stdout + proc.stderr)
        return proc.stdout if ok else proc.stderr

    def cli(self, op, data=None, ok=True):
        args = self.command + [op]
        if op != "classify":
            args.append("demo")
        output = self.invoke(args, data, ok)
        return json.loads(output) if ok else output

    def test_skills(self):
        if not (MAIN / "SKILL.md").is_file():
            self.fail("Missing Proofloop skill set")
        self.assertEqual({p.parent.name for p in SKILLS.glob("*/SKILL.md")}, NAMES)
        guide = (MAIN / "SKILL.md").read_text()
        for role in ROLES:
            self.assertIn("proofloop-" + role, guide)
        self.assertIn("PROOFLOOP-ROLE", guide)
        docs = [SKILLS / name / "SKILL.md" for name in NAMES]
        for doc in docs:
            sections = doc.read_text().split("---", 2)
            self.assertEqual(len(sections), 3, f"Missing metadata in {doc}")
            metadata = sections[1]
            self.assertRegex(metadata, rf"(?m)^name: {doc.parent.name}$")
            self.assertRegex(metadata, r"(?m)^description: \S")
        for name in ("protocol.md", "example.md"):
            docs.append(MAIN / "references" / name)
        for doc in docs:
            body = doc.read_text()
            self.assertRegex(body, r"(?i)\b(the|and|with|for)\b", str(doc))
            self.assertNotRegex(
                body, r"skills/desarrollo-verificado/|DV-ROL|\bdv-|protocolo\.md|ejemplo\.md"
            )
            for link in re.findall(r"\]\(([^)#]+\.md)(?:#[^)]*)?\)", body):
                if "://" not in link:
                    self.assertTrue((doc.parent / link).is_file(), f"{doc} links to {link}")

    def start_checked(self, facts):
        check = {
            "name": "sample", "kind": "test", "covers": ["S1"],
            "cmd": [sys.executable, "-B", "sample_test.py"],
            "red": "^AssertionError: Missing output$", "passed": "^PASS sample$",
        }
        plan = {
            "request": "Create an output file", "author": "builder", "facts": facts,
            "findings": "F1 The file is missing.", "design": "D1 Write the file.",
            "criteria": {"S1": "The output file exists."}, "checks": [check],
        }
        started = self.cli("start", plan)
        (self.project / "sample_test.py").write_text(
            "from pathlib import Path\n"
            "assert Path('output').is_file(), 'Missing output'\n"
            "print('PASS sample')\n"
        )
        self.cli("red")
        (self.project / "output").touch()
        self.cli("check")
        return started

    def finish(self, full):
        status = self.cli("status")
        report = {
            "by": "qa",
            "candidate": status["candidate"],
            "evidence": {"S1": "The sample output file exists."},
        }
        self.cli("close", ok=False)
        self.cli("accept", report)
        if full:
            self.assertEqual(self.cli("status")["next"], "review")
            self.cli("close", ok=False)
            self.cli("review", report, ok=False)
            self.cli("review", dict(report, by="reviewer"))
        self.assertEqual(self.cli("close")["result"], "VERIFIED")

    def test_cli(self):
        if not CLI.is_file():
            self.fail("Missing Proofloop CLI")
        self.assertIn("proofloop", self.invoke(self.command + ["--help"]).lower())
        self.assertEqual(self.cli("classify", FACTS)["route"], "quick")
        for key in FACTS:
            missing = FACTS.copy()
            del missing[key]
            for facts in (missing, {**FACTS, key: False}):
                self.assertEqual(self.cli("classify", facts)["route"], "full")
        diagnostic = self.cli("start", {}, ok=False)
        self.assertRegex(diagnostic, r"(?i)request|missing|required|invalid|pending")
        self.assertNotIn("PENDIENTE", diagnostic)
        self.assertEqual(self.start_checked(FACTS)["route"], "quick")
        spec = self.invoke(self.command + ["show", "demo"])
        self.assertRegex(spec, r"(?i)acceptance criteria")
        self.finish(full=False)
        self.cli("escalate", {"reason": "The output is now public."})
        self.assertEqual(self.cli("status")["route"], "full")
        self.finish(full=True)

    def test_upgrade(self):
        if not INSTALL.is_file():
            self.fail("Missing Proofloop installer")
        for provider in PROVIDERS:
            path = self.home / provider
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("Keep this rule.\n")

        # Generate genuine pins, evidence and absolute log paths in the old layout.
        legacy = self.home / ".local/state/desarrollo-verificado"
        self.env["PROOFLOOP_HOME"] = str(legacy)
        started = self.start_checked({})
        del self.env["PROOFLOOP_HOME"]
        folder = Path(started["state"])
        self.assertEqual(folder.parent.parent, legacy / "runs")
        db = folder / "state.json"
        state = json.loads(db.read_text())
        state["route"] = "completa"
        db.write_text(json.dumps(state))
        history = Path(started["docs"]) / "spec.md"
        original = history.read_bytes()
        log = Path(state["checks"]["sample"]["log"])
        evidence = log.read_bytes()

        install = [sys.executable, "-B", str(INSTALL)]
        self.invoke(install)
        self.invoke(install)
        for provider in PROVIDERS:
            text = (self.home / provider).read_text()
            self.assertEqual(text.count("PROOFLOOP-ROLE"), 1)
            self.assertIn("~/.agents/skills/proofloop/SKILL.md", text)
        for channel in (".agents/skills", ".claude/skills"):
            files = (self.home / channel).glob("*/SKILL.md")
            self.assertEqual({p.parent.name for p in files}, NAMES)
        self.command = [str(self.home / ".local/bin/proofloop")]
        status = self.cli("status")
        self.assertEqual(status["route"], "full")
        self.assertEqual(status["pin"], started["pin"])
        self.assertIn(original.decode(), self.invoke(self.command + ["show", "demo"]))
        self.finish(full=True)
        self.invoke(install + ["--remove"])
        self.assertFalse(os.path.lexists(self.command[0]))
        for provider in PROVIDERS:
            self.assertEqual((self.home / provider).read_text(), "Keep this rule.\n")
        self.assertEqual(history.read_bytes(), original)
        self.assertEqual(log.read_bytes(), evidence)

    def test_package(self):
        readme = ROOT / "README.md"
        if not readme.is_file():
            self.fail("Missing Proofloop README")
        instructions = readme.read_text()
        for term in ("Proofloop", "install.py", "--remove", "unittest discover"):
            self.assertIn(term, instructions)
        self.assertRegex(instructions, r"(?i)upgrad|migrat|legacy")
        # A source archive has neither repository metadata nor local run data.
        checkout = self.home / "clean checkout"
        shutil.copytree(
            SKILLS, checkout / "skills", ignore=shutil.ignore_patterns("__pycache__")
        )
        shutil.copy2(INSTALL, checkout / "install.py")
        for module in ("proofloop", "history", "plan", "checks", "reports"):
            path = checkout / "skills/proofloop/scripts" / (module + ".py")
            self.assertTrue(path.is_file(), str(path))
        self.invoke([sys.executable, "-B", str(checkout / "install.py")])
        shutil.rmtree(checkout)
        self.command = [str(self.home / ".local/bin/proofloop")]
        self.assertEqual(self.cli("classify", FACTS)["route"], "quick")
