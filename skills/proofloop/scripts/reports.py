"""Optional JUnit XML and XCResult reading for the process that just ran."""

import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


def xcode(path):
    return json.loads(
        subprocess.check_output(
            [
                "xcrun",
                "xcresulttool",
                "get",
                "test-results",
                "tests",
                "--path",
                str(path),
            ],
            timeout=120,
            stderr=subprocess.STDOUT,
        )
    )


def nodes(rows):
    for row in rows:
        if row.get("nodeType") == "Test Case":
            children = list(flatten(row.get("children", [])))
            details = " ".join(
                str(x.get("name", ""))
                for x in children
                if x.get("nodeType") == "Failure Message"
            )
            result = row.get("result", "unknown")
            if (
                any(
                    x.get("nodeType") == "Test Case Run" and x.get("result") != "Passed"
                    for x in children
                )
                and result == "Passed"
            ):
                result = "Inconsistent"
            yield [row.get("name", ""), row.get("nodeIdentifier", "")], result, details
        else:
            yield from nodes(row.get("children", []))


def flatten(rows):
    for item in rows:
        yield item
        yield from flatten(item.get("children", []))


def junit(path):
    root = ET.parse(path).getroot()
    for test in root.iter():
        if test.tag.rsplit("}", 1)[-1] != "testcase":
            continue
        name = test.get("name", "")
        status = "Passed"
        details = []
        for child in test:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag in {"failure", "error", "skipped", "flakyFailure", "rerunFailure"}:
                status = "Failed" if tag == "failure" else "Invalid"
                details.append(child.get("message", "") + " " + (child.text or ""))
        if test.get("status", "").lower() in {"disabled", "notrun", "skipped"}:
            status = "Invalid"
        yield [name, test.get("classname", "") + "." + name], status, " ".join(details)


def inspect(report, root, run, start, red):
    if not report:
        return True, ""
    case_names = set(report["cases"])
    try:
        if report["format"] == "xcresult":
            path = Path(report["path"].replace("{run}", run))
            if (
                not path.is_dir()
                or path.is_symlink()
                or path.stat().st_mtime_ns < start
            ):
                return False, "XCResult missing or stale"
            entries = list(nodes(xcode(path)["testNodes"]))
        else:
            entries = []
            for path in root.glob(report["path"]):
                if (
                    path.is_file()
                    and not path.is_symlink()
                    and path.stat().st_mtime_ns >= start
                ):
                    entries.extend(junit(path))
        observed = set()
        failed = set()
        invalid = False
        details = []
        for ids, result, detail in entries:
            observed.update(filter(bool, ids))
            if result == "Failed":
                failed.update(ids)
            elif result != "Passed":
                invalid = True
            details.append(result + " · " + " / ".join(ids) + " " + detail)
        missing = case_names - observed
        ok = bool(entries) and not missing and not invalid
        ok = ok and (bool(case_names & failed) if red else not failed)
        if missing:
            details.append("Missing current cases: " + repr(sorted(missing)))
        return ok, "\n".join(details)
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        ET.ParseError,
        subprocess.SubprocessError,
    ) as e:
        return False, "Invalid report: " + str(e)
