#!/usr/bin/env python3
"""Install or disconnect Proofloop in the local profile without touching T3 settings."""

import argparse
import hashlib
import os
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
SKILLS_DIR = SOURCE / "skills"
SKILLS = ["proofloop"] + [
    "proofloop-" + x
    for x in [
        "triage",
        "research",
        "spec",
        "test",
        "implement",
        "acceptance",
        "review",
        "ui",
        "fix",
    ]
]
PROVIDERS = [
    ".codex/AGENTS.md",
    ".pi/agent/AGENTS.md",
    ".claude/CLAUDE.md",
    ".config/opencode/AGENTS.md",
]
OPEN = "<!-- proofloop:inicio -->"
CLOSE = "<!-- proofloop:fin -->"
GUIDE = (
    OPEN
    + """
## Software development

For a request to implement, fix, port or refactor code, automatically activate the `proofloop` skill and read `~/.agents/skills/proofloop/SKILL.md` before editing. Follow its two routes, delegate the roles it indicates and run the checks. Advance without asking for confirmation between phases. A continuation of the same change keeps its ID. Respect project restrictions and the user's specific instructions.

If you are a subagent or the assignment includes `PROOFLOOP-ROLE`, perform only the assigned role without starting another orchestration. Queries, proposals, reviews with no implementation assignment and administration or Git operations on their own stay outside the flow.
"""
    + CLOSE
    + "\n"
)
LEGACY_OPEN = "<!-- desarrollo-verificado:inicio -->"
LEGACY_CLOSE = "<!-- desarrollo-verificado:fin -->"
LEGACY_GUIDE = '<!-- desarrollo-verificado:inicio -->\n## Desarrollo de software\n\nPara una solicitud de implementar, corregir, portar o refactorizar código, activa automáticamente la skill `desarrollo-verificado` y lee `~/.agents/skills/desarrollo-verificado/SKILL.md` antes de editar. Sigue sus dos rutas, delega los roles que indica y ejecuta los controles. Avanza sin pedir confirmación entre fases. Una continuación del mismo cambio conserva su ID. Respeta las restricciones del proyecto y las instrucciones específicas del usuario.\n\nSi eres un subagente o el encargo incluye `DV-ROL`, realiza únicamente el rol asignado sin iniciar otra orquestación. Las consultas, propuestas, revisiones sin encargo de implementación y operaciones de administración o Git por sí solas quedan fuera del flujo.\n<!-- desarrollo-verificado:fin -->\n'


def manifest():
    items = {}
    for skill in SKILLS:
        folder = SKILLS_DIR / skill
        if not (folder / "SKILL.md").is_file():
            raise SystemExit("Missing " + skill)
        for f in folder.rglob("*"):
            if (
                f.is_file()
                and not f.name.startswith(".")
                and "__pycache__" not in f.parts
            ):
                items[f.relative_to(SKILLS_DIR)] = f.read_bytes()
    return items


def update(path, content):
    if not content:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(content.encode())
    if path.exists():
        os.chmod(tmp.name, path.stat().st_mode & 0o777)
    os.replace(tmp.name, path)


def strip_block(prior, open_mark, close_mark, recognized, path):
    """Remove a previously installed block only when it is intact and recognized."""
    if open_mark not in prior and close_mark not in prior:
        return prior
    if (
        prior.count(open_mark) != 1
        or prior.count(close_mark) != 1
        or prior.index(close_mark) < prior.index(open_mark)
    ):
        raise SystemExit("Conflicting markers in " + str(path))
    start = prior.index(open_mark)
    end = prior.index(close_mark) + len(close_mark)
    if prior[end : end + 1] == "\n":
        end += 1
    if prior[start:end] != recognized:
        raise SystemExit("Modified rules, preserved in " + str(path))
    return prior[:start] + prior[end:]


def install(home, remove=False):
    base = home / ".local/share/proofloop"
    current = base / "current"
    links = {
        home / channel / skill: current / skill
        for skill in SKILLS
        for channel in (".agents/skills", ".claude/skills")
    }
    links[home / ".local/bin/proofloop"] = current / "proofloop/scripts/proofloop.py"
    for path, target in links.items():
        if os.path.lexists(path) and not (
            path.is_symlink() and os.readlink(path) == str(target)
        ):
            raise SystemExit("Path occupied, preserved: " + str(path))
    if os.path.lexists(current) and (
        not current.is_symlink()
        or current.resolve().parent != (base / "versions").resolve()
    ):
        raise SystemExit("Foreign version link")
    changes = {}
    for name in PROVIDERS:
        path = home / name
        if path.is_symlink():
            raise SystemExit("Link not altered: " + str(path))
        prior = path.read_bytes().decode() if path.exists() else ""
        # Retire the recognized legacy block so no duplicate delegation remains.
        result = strip_block(prior, LEGACY_OPEN, LEGACY_CLOSE, LEGACY_GUIDE, path)
        result = strip_block(result, OPEN, CLOSE, GUIDE, path)
        if not remove:
            result = result + ("" if not result or result.endswith("\n") else "\n") + GUIDE
        if prior != result:
            changes[path] = result
    if remove:
        for path in links:
            path.unlink(missing_ok=True)
        current.unlink(missing_ok=True)
    else:
        items = manifest()
        h = hashlib.sha256()
        for path, raw in sorted(items.items()):
            h.update(str(path).encode() + b"\x00" + hashlib.sha256(raw).digest())
        dest = base / "versions" / h.hexdigest()[:20]
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                stage = Path(tmp) / "version"
                for path, raw in items.items():
                    target = stage / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(raw)
                (stage / "proofloop/scripts/proofloop.py").chmod(0o755)
                stage.rename(dest)
        for path, raw in items.items():
            if (dest / path).read_bytes() != raw:
                raise SystemExit("Installed version altered: " + str(path))
        switch = base / ("current." + str(os.getpid()))
        switch.symlink_to(dest)
        switch.replace(current)
        for path, target in links.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.is_symlink():
                path.symlink_to(target)
    for path, result in changes.items():
        update(path, result)
    print("Removed" if remove else "Installed at " + str(current.resolve()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--remove",
        action="store_true",
        help="Remove rules and links, keeping specifications and history",
    )
    install(Path.home(), parser.parse_args().remove)
