import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills/proofloop/scripts")
)
from checks import execute


class Informes(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.report = {
            "format": "junit",
            "path": "*.xml",
            "cases": ["Buscar.testEspacio"],
        }
        self.control = {
            "name": "u",
            "kind": "test",
            "passed": "BUILD SUCCESSFUL",
            "red": "AssertionError: espacio",
            "report": self.report,
            "cmd": [sys.executable, "-c", "print('BUILD SUCCESSFUL')"],
        }

    def xml(self, case="testEspacio", child="", exitcode=0):
        data = f'<testsuite><testcase classname="Buscar" name="{case}">{child}</testcase></testsuite>'
        self.control["cmd"] = [
            sys.executable,
            "-c",
            f"open('r.xml','w').write({data!r});print('BUILD SUCCESSFUL');exit({exitcode})",
        ]
        return execute(self.root, self.root, self.control, red=exitcode != 0)["ok"]

    def test_junit(self):
        self.assertTrue(self.xml())
        self.assertFalse(self.xml(case="otro"))
        self.assertFalse(self.xml(child="<skipped/>"))
        self.assertFalse(self.xml(child="<failure/>"))
        self.assertTrue(
            self.xml(child="<failure>AssertionError: espacio</failure>", exitcode=1)
        )
        self.assertFalse(self.xml(child="<error>error de carga</error>", exitcode=1))

    def test_informe_anterior_y_ausente(self):
        self.assertFalse(execute(self.root, self.root, self.control)["ok"])
        self.assertTrue(self.xml())
        os.utime(self.root / "r.xml", (1, 1))
        self.control["cmd"] = [sys.executable, "-c", "print('BUILD SUCCESSFUL')"]
        self.assertFalse(execute(self.root, self.root, self.control)["ok"])

    def test_xcresult(self):
        self.report.update(
            format="xcresult", path="{run}.xcresult", cases=["testEspacio()"]
        )
        self.control["cmd"] = [
            sys.executable,
            "-c",
            "import sys,os;os.mkdir(sys.argv[1]);print('BUILD SUCCESSFUL')",
            "{run}.xcresult",
        ]
        with patch("reports.xcode") as parser:
            parser.return_value = {
                "testNodes": [
                    {
                        "nodeType": "Test Case",
                        "name": "testEspacio()",
                        "result": "Passed",
                    }
                ]
            }
            self.assertTrue(execute(self.root, self.root, self.control)["ok"])
            parser.return_value = {
                "testNodes": [
                    {
                        "nodeType": "Test Case",
                        "name": "testEspacio()",
                        "result": "Skipped",
                    }
                ]
            }
            self.assertFalse(execute(self.root, self.root, self.control)["ok"])
