import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DV = Path(__file__).resolve().parents[1] / "skills/proofloop/scripts/proofloop.py"
FACTS = {"understood": True, "local": True, "single_area": True, "low_risk": True}


def plan():
    return {
        "request": "Devuelve 42",
        "facts": FACTS.copy(),
        "findings": "F1 en f.py devuelve 0",
        "design": "D1 sustituye 0 por 42 según F1 y S1",
        "author": "dev",
        "criteria": {"S1": "El cliente obtiene 42 al invocar f()"},
        "checks": [
            {
                "name": "unit",
                "kind": "test",
                "cmd": [sys.executable, "-B", "test.py"],
                "red": "AssertionError: esperado 42",
                "passed": "^PASS test_f$",
                "covers": ["S1"],
            }
        ],
    }


class Flujo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "proyecto con espacios"
        self.root.mkdir()
        self.env = {**os.environ, "PROOFLOOP_HOME": str(Path(tmp.name) / "state")}
        self.write("f.py", "def f(): return 0\n")
        self.p = plan()
        self.report = {
            "by": "qa",
            "evidence": {"S1": "f() da 42 al importarlo desde otro módulo"},
        }

    def write(self, name, data):
        (self.root / name).write_text(data)

    def cli(self, op, data=None, ok=True, more=()):
        if op in ("accept", "review") and "candidate" not in data:
            data = {**data, "candidate": json.loads(self.cli("status"))["candidate"]}
        args = [sys.executable, "-B", str(DV), op]
        if op != "classify":
            args.append("demo")
        proc = subprocess.run(
            args + list(more),
            cwd=self.root,
            check=False,
            env=self.env,
            input=json.dumps(data),
            capture_output=True,
            text=True,
            timeout=20,
        )
        if ok:
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        else:
            self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertNotIn("Traceback", proc.stderr)
        return proc.stdout if ok else proc.stderr

    def red(self):
        self.cli("start", self.p)
        self.write(
            "test.py",
            "from f import f\nassert f()==42, 'esperado 42'\nprint('PASS test_f')\n",
        )
        self.cli("red")

    def green(self):
        self.red()
        self.write("f.py", "def f(): return 42\n")
        self.cli("check")

    def test_clasificacion_y_escalado(self):
        self.assertIn('"quick"', self.cli("classify", FACTS))
        self.assertIn('"full"', self.cli("classify", {}))
        for key in FACTS:
            self.assertIn('"full"', self.cli("classify", {**FACTS, key: False}))
        self.cli("classify", {"local": "false"}, ok=False)
        self.green()
        self.cli("escalate", {"reason": "Aparece una API pública"})
        self.assertIn('"full"', self.cli("status"))
        self.cli("close", ok=False)

    def test_corta_y_codigo_posterior(self):
        self.green()
        self.cli("close", ok=False)
        self.cli("accept", {**self.report, "by": "dev"}, ok=False)
        self.cli("accept", self.report)
        self.assertIn("VERIFIED", self.cli("close"))
        self.write("archivo-nuevo", "otra cosa")
        self.cli("close", ok=False)
        self.cli("accept", self.report, ok=False)

    def test_completa_y_prueba_visual(self):
        self.p.update(ui=["S1"])
        self.p["facts"]["local"] = False
        self.green()
        self.cli("accept", self.report, ok=False)
        self.write("imagen.txt", "captura fuera del proyecto")
        artifact = self.root.parent / "traza.txt"
        (self.root / "imagen.txt").rename(artifact)
        self.report.update(artifacts={"S1": str(artifact)})
        self.cli("accept", self.report)
        self.cli("close", ok=False)
        self.cli("review", self.report, ok=False)
        self.cli("review", {**self.report, "by": "revisor"})
        self.cli("close")
        artifact.write_text("modificado")
        self.cli("close", ok=False)

    def test_control_sin_red_ni_evidencia(self):
        self.cli("start", self.p)
        self.write("test.py", "print('PASS test_f')\n")
        self.cli("red", ok=False)
        diagnostic = self.cli("check", ok=False)
        self.assertIn("Missing RED evidence for unit", diagnostic)
        self.assertNotIn("evidencia", diagnostic)
        rejection = self.cli("reject", {}, ok=False)
        self.assertIn("Missing author or reason", rejection)
        self.cli("close", ok=False)

    def test_plan_invalido(self):
        for bad in ({"checks": []}, {"criteria": {}}, {"ui": ["S2"]}, {"checks": [{}]}):
            self.cli("start", {**self.p, **bad}, ok=False)
        self.p["checks"][0].update(passed=".*")
        self.cli("start", self.p, ok=False)

    def test_prueba_vacia_y_salida_incorrecta(self):
        self.red()
        self.write("test.py", "print('0 tests')\n")
        self.cli("check", ok=False)
        self.write("test.py", "print('PASS test_f')\nexit(2)")
        self.cli("check", ok=False)
        self.cli("close", ok=False)

    def test_errores_de_infraestructura(self):
        self.cli("start", self.p)
        self.cli("red", ok=False)
        self.write("test.py", "raise RuntimeError('otro motivo')\n")
        self.cli("red", ok=False)

    def test_historial_y_correcciones(self):
        self.green()
        base = self.root / "docs/specs/demo/spec.md"
        data = base.read_bytes()
        self.cli(
            "reject", {"by": "qa", "reason": "Un caso sigue fallando", "ids": ["S1"]}
        )
        self.cli("accept", self.report, ok=False)
        self.cli(
            "append",
            {
                "summary": "S1 · se corrigió el caso y se repitió la prueba",
                "ids": ["S1"],
            },
        )
        self.assertEqual(base.read_bytes(), data)
        self.assertTrue((base.parent / "A001.md").exists())
        self.cli("check")
        self.cli("accept", self.report)
        self.cli("close")
        base.write_bytes(data + b" ")
        self.cli("close", ok=False)
        self.cli("status", ok=False)

    def test_fallo_posterior_invalida_un_exito(self):
        flag = self.root.parent / "fallo"
        self.p["checks"].append(
            {
                "name": "extra",
                "kind": "build",
                "cmd": [
                    sys.executable,
                    "-c",
                    "from pathlib import Path; print('ok'); exit(int(Path('../fallo').exists()))",
                ],
                "passed": "ok",
            }
        )
        self.green()
        self.cli("accept", self.report)
        self.cli("close")
        flag.touch()
        self.cli("check", ok=False)
        self.cli("close", ok=False)

    def test_git_arbol_sucio_y_archivos_ignorados(self):
        def git(*args):
            subprocess.run(
                ["git", *args], cwd=self.root, check=True, capture_output=True
            )

        git("init")
        self.write(".gitignore", "salida/\n")
        git("add", "f.py")
        self.green()
        self.cli("accept", self.report)
        (self.root / "salida").mkdir()
        self.write("salida/build.tmp", "1")
        self.cli("close")
        self.write("f.py", "def f():return 0\n")
        self.cli("close", ok=False)

    def test_informe_tardio(self):
        self.green()
        old = json.loads(self.cli("status"))["candidate"]
        self.write("f.py", "def f():return 42\n")
        self.cli("check")
        self.cli("accept", {**self.report, "candidate": old}, ok=False)
        self.cli("accept", self.report)
        self.cli("close")

    def test_ampliacion_y_enmienda(self):
        self.green()
        self.cli("accept", self.report)
        self.cli("close")
        self.p["design"] = "D2 · prueba de compatibilidad"
        self.cli("amend", {"source": "Se ha identificado otro caso", "plan": self.p})
        self.cli("close", ok=False)
        self.p["criteria"]["S2"] = "Mantener la firma"
        self.p["checks"].append(
            {
                "name": "firma",
                "kind": "check",
                "cmd": [
                    sys.executable,
                    "-B",
                    "-c",
                    "import inspect,f;print(inspect.signature(f.f))",
                ],
                "passed": r"^\(\)$",
                "covers": ["S2"],
            }
        )
        self.p["exception"] = {"S2": "Compatibilidad existente, pasa ya en la base"}
        self.cli(
            "amend", {"source": "No debe cambiar criterios", "plan": self.p}, ok=False
        )
        self.cli("change", {"source": "El usuario exige S2", "plan": self.p})
        self.cli("check")
        self.cli("accept", self.report, ok=False)
        self.report["evidence"]["S2"] = "La firma sigue sin parámetros"
        self.cli("accept", self.report)
        self.cli("close")
