"""Stores the base and numbered appendices. The orchestrator keeps the fingerprint outside the tree."""

import argparse
import hashlib
import sys
from pathlib import Path


def read_input():
    data = sys.stdin.buffer.read()
    if not data.decode("utf-8").strip():
        raise ValueError("The Markdown text is empty")
    return data


def load(folder):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("A local specification directory is required")
    files = [folder / "spec.md"]
    count = len(list(folder.glob("A*.md")))
    files.extend(folder / f"A{i:03d}.md" for i in range(1, count + 1))
    docs = []
    for path in files:
        if path.is_symlink() or not path.is_file():
            raise ValueError(
                f"Missing a regular document or numbering gap in {path.name}"
            )
        docs.append((path.name, path.read_bytes()))
    return docs


def digest(docs):
    result = hashlib.sha256()
    for name, data in docs:
        result.update(name.encode("ascii") + b"\x00")
        result.update(hashlib.sha256(data).digest())
    return result.hexdigest()


def add(folder, docs, name, data):
    # Exclusive creation prevents overwriting another writer's round.
    with (folder / name).open("xb") as file:
        file.write(data)
    expected = digest(docs + [(name, data)])
    if digest(load(folder)) != expected:
        raise ValueError("Concurrent change. Review the write before continuing")
    print(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("init", "append", "check", "show"):
        command = commands.add_parser(action)
        command.add_argument("folder", type=Path)
        if action != "init":
            command.add_argument(
                "expected", help="Latest fingerprint recorded by the orchestrator"
            )
    args = parser.parse_args()
    folder = args.folder
    if args.action == "init":
        data = read_input()
        folder.mkdir(parents=True, exist_ok=False)
        add(folder, [], "spec.md", data)
        return

    docs = load(folder)
    if digest(docs) != args.expected:
        raise ValueError(
            "Fingerprint mismatch. Compare with the orchestrator-held history"
        )
    if args.action == "append":
        number = f"A{len(docs):03d}"
        body = read_input()
        if body.startswith(b"# "):
            body = body[2:]
        add(folder, docs, f"{number}.md", f"# {number} · ".encode() + body)
    elif args.action == "check":
        print(args.expected)
    else:
        sys.stdout.buffer.write(b"\n\n---\n\n".join(data for _, data in docs))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"History not validated. {error}")
