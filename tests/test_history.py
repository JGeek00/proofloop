import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1] / "skills/proofloop/scripts/history.py"
)
BASE = "# Buscador\n\nS1 · Conservar el texto introducido, incluido «a ».\n"


class Historial(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.folder = Path(area.name) / "buscador"

    def cli(self, op, pin=None, contenido="", ok=True):
        args = [sys.executable, str(SCRIPT), op, str(self.folder)]
        if pin is not None:
            args.append(pin)
        result = subprocess.run(
            args, check=False, input=contenido, text=True, capture_output=True
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("Traceback", result.stderr)
        return result.stdout.strip()

    def crear(self):
        pin = self.cli("init", contenido=BASE)
        self.assertRegex(pin, r"^[a-f0-9]{64}$")
        return pin

    def test_dos_rondas_sin_tocar_anteriores(self):
        v1 = self.crear()
        self.assertEqual((self.folder / "spec.md").read_text(), BASE)
        v2 = self.cli("append", v1, "# Corrección · S1\n\nCaso uno")
        a = self.folder / "A001.md"
        anterior = hashlib.sha256(a.read_bytes()).digest()
        v3 = self.cli("append", v2, "# Corrección · S1\n\nCaso dos")
        self.assertEqual(len({v1, v2, v3}), 3)
        self.assertEqual((self.folder / "spec.md").read_text(), BASE)
        self.assertEqual(hashlib.sha256(a.read_bytes()).digest(), anterior)
        self.assertIn("Caso dos", (self.folder / "A002.md").read_text())
        self.assertEqual(self.cli("check", v3), v3)
        todo = self.cli("show", v3)
        self.assertTrue(todo.startswith(BASE))
        self.assertLess(todo.index("Caso uno"), todo.index("Caso dos"))
        self.assertIn("A001", todo)
        self.assertIn("A002", todo)

    def test_no_sobrescribir_ni_aceptar_una_huella_antigua(self):
        pin = self.crear()
        self.cli("init", contenido="# Distinta", ok=False)
        v2 = self.cli("append", pin, "# Corrección · S1\n\nEvidencia")
        self.cli("append", pin, "# Obsoleta", ok=False)
        self.assertFalse((self.folder / "A002.md").exists())
        self.assertEqual(self.cli("check", v2), v2)

    def test_manipulacion_de_la_base(self):
        pin = self.crear()
        (self.folder / "spec.md").write_text(BASE.replace("a ", "a"))
        for op in ("check", "append", "show"):
            self.cli(op, pin, "# Otra ronda", ok=False)
        self.assertFalse((self.folder / "A001.md").exists())

    def test_edicion_y_borrado_de_apendices(self):
        v2 = self.cli("append", self.crear(), "# Ronda 1\n\nResultado")
        v3 = self.cli("append", v2, "# Ronda 2\n\nResultado")
        a1 = self.folder / "A001.md"
        a1.write_text("Cambio")
        self.cli("check", v3, ok=False)
        a1.unlink()
        self.cli("check", v3, ok=False)
        self.cli("append", v3, "# Otra ronda", ok=False)

    def test_entrada_vacia_o_sin_huella(self):
        self.cli("init", contenido="  ", ok=False)
        pin = self.crear()
        self.cli("append", pin, "\n", ok=False)
        self.cli("append", contenido="# Sin huella", ok=False)
        self.cli("check", ok=False)
        self.assertFalse((self.folder / "A001.md").exists())

    def test_enlace_a_otro_archivo(self):
        pin = self.crear()
        original = self.folder / "spec.md"
        fuera = self.folder.parent / "externo.md"
        original.rename(fuera)
        original.symlink_to(fuera)
        self.cli("check", pin, ok=False)
        self.cli("append", pin, "# Otra ronda", ok=False)
        self.assertEqual(fuera.read_text(), BASE)

    def test_vista_conjunta_del_ejemplo_de_android(self):
        ejemplo = (SCRIPT.parents[1] / "references/example.md").read_text(
            encoding="utf-8"
        )
        base, primera, segunda = ejemplo.split("\n\n---\n\n")
        pin = self.cli("init", contenido=base)
        pin = self.cli("append", pin, primera.replace("# A001 · ", "# ", 1))
        pin = self.cli("append", pin, segunda.replace("# A002 · ", "# ", 1))
        self.assertEqual(self.cli("show", pin), ejemplo.strip())
