"""Checkout fingerprint and reproducible execution of predefined checks."""

import hashlib
import os
import re
import signal
import subprocess
import time
import uuid
from pathlib import Path

import reports
from plan import canonical


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 512), b""):
            h.update(chunk)
    return h.hexdigest()


def files(root):
    if (root / ".git").exists():
        data = subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=root,
        )
        return sorted({os.fsdecode(f) for f in data.split(b"\0") if f})
    names = []
    for base, dirs, filenames in os.walk(root, onerror=raise_error):
        for d in dirs[:]:
            if d in {
                ".git",
                "__pycache__",
                "node_modules",
                ".pytest_cache",
                ".venv",
                ".gradle",
            }:
                dirs.remove(d)
            elif (Path(base) / d).is_symlink():
                dirs.remove(d)
                filenames.append(d)
        names += [str((Path(base) / f).relative_to(root)) for f in filenames]
    return sorted(names)


def raise_error(error):
    raise error


def fingerprint(root, docs):
    h = hashlib.sha256()
    for name in files(root):
        p = root / name
        if p.parent == docs and (
            p.name == "spec.md" or re.fullmatch(r"A\d+\.md", p.name)
        ):
            continue
        if p.is_symlink():
            key = ["link", os.readlink(p)]
        elif p.is_file():
            key = [p.stat().st_mode & 0o111, file_hash(p)]
        elif p.is_dir() and (p / ".git").exists():
            key = ["submodule", fingerprint(p, docs)]
        elif not p.exists():
            continue
        else:
            raise ValueError("Cannot fingerprint " + name)
        h.update(canonical([name, key]))
    return h.hexdigest()


def execute(root, state, c, red=False):
    """Never interprets a shell line nor trusts a PASS written by an agent."""
    target = state / "logs" / (uuid.uuid4().hex + ".log")
    target.parent.mkdir(exist_ok=True)
    run = str(target.with_suffix(""))
    start = time.time_ns()
    t = time.monotonic()
    with target.open("xb") as log:
        proc = subprocess.Popen(
            [arg.replace("{run}", run) for arg in c["cmd"]],
            cwd=root,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            code = proc.wait(timeout=c.get("timeout", 1200))
        except BaseException:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise
    verified, note = reports.inspect(c.get("report"), root, run, start, red)
    if note:
        with target.open("a", encoding="utf-8") as log:
            log.write("\n" + note + "\n")
    output = re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", target.read_text(errors="replace"))
    matches = re.search(c["red" if red else "passed"], output, re.MULTILINE)
    valid = (0 < code < 126 if red else code == 0) and bool(matches) and verified
    if c["kind"] == "test":
        empty = r"(?im)^\s*(?:[ℹ✔]\s*)?(?:ran 0 tests?\b|tests?\s*:?\s*0\b|0 (?:tests?|passed)\b|no tests (?:run|found|collected)|executed 0 tests?\b)"
        if re.search(empty, output) or (
            not red
            and re.search(
                r"(?im)^(?:# |ℹ )?(?:(?:fail(?:ed|ures)?|cancelled)\s*[:=]?\s*[1-9]\d*\b|[1-9]\d* failed\b|FAILED \()",
                output,
            )
        ):
            valid = False
    return {
        "ok": valid,
        "exit": code,
        "log": str(target),
        "digest": file_hash(target),
        "seconds": round(time.monotonic() - t, 2),
        "match": matches.group(0)[:220] if matches else "",
    }


def intact(record):
    path = Path(record["log"])
    return (
        record["ok"]
        and path.is_file()
        and not path.is_symlink()
        and file_hash(path) == record["digest"]
    )
