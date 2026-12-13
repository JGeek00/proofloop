#!/usr/bin/env python3
"""Proofloop local orchestration. JSON on stdin, JSON on stdout."""

import sys

sys.dont_write_bytecode = True
import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from checks import execute, file_hash, fingerprint, intact
from history import digest, load
from plan import canonical, classify, render, require, text, validate


def output(data):
    print(json.dumps(data, ensure_ascii=False, indent=2), flush=True)


def payload():
    data = json.load(sys.stdin)
    require(isinstance(data, dict), "Expected a JSON object on stdin")
    return data


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def signature(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def independent(plan, who):
    require(
        text(who) and who.strip().casefold() != plan["author"].strip().casefold(),
        "Acceptance and review must come from a different person or agent",
    )


@contextmanager
def lock(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (path / ".lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def verify_docs(state, docs):
    require(
        digest(load(docs)) == state["pin"],
        "The history has been altered. Restore the original",
    )
    require(
        signature(state["plan"]) == state["contract"],
        "The plan changed outside the history",
    )


def record_doc(state, docs, body, first=False):
    if first:
        docs.mkdir(parents=True, exist_ok=False)
        previous, name = [], "spec.md"
    else:
        verify_docs(state, docs)
        previous = load(docs)
        num = f"A{len(previous):03d}"
        name = num + ".md"
        body = "# " + num + " · " + body
    data = body.encode()
    with (docs / name).open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    state["pin"] = digest(previous + [(name, data)])
    require(state["pin"] == digest(load(docs)), "Conflict while creating the history")
    state["events"].append({"at": now(), "doc": name, "pin": state["pin"]})


def save(folder, state):
    temp = folder / "next.json"
    with temp.open("w") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    temp.replace(folder / "state.json")


def clear_verdicts(s):
    s["verdicts"] = {}


def invalidate(s):
    clear_verdicts(s)
    s["checks"] = {}
    s["version"] = None


def require_checks(s, version):
    require(s["version"] == version, "Version not checked. Run check")
    for c in s["plan"]["checks"]:
        name = c["name"]
        if "red" in c:
            require(
                name in s["red"] and intact(s["red"][name]),
                "Missing a valid RED for " + name,
            )
        require(
            name in s["checks"] and intact(s["checks"][name]),
            "Pending or invalid check " + name,
        )


def validate_report(data, plan, candidate):
    require(
        data.get("candidate") == candidate,
        "The report does not identify the current delivery. Verify again",
    )
    independent(plan, data.get("by"))
    require(
        isinstance(data.get("evidence"), dict)
        and set(data["evidence"]) == set(plan["criteria"])
        and all(text(x) for x in data["evidence"].values()),
        "Evidence is required for every criterion (S#)",
    )
    files = data.get("artifacts", {})
    require(
        isinstance(files, dict) and set(files) <= set(plan["criteria"]),
        "Invalid artifacts",
    )
    for k in plan.get("ui", []):
        require(k in files, "Missing visual evidence or execution trace for " + k)
    result = {}
    for key, name in files.items():
        require(text(name), "Expected an evidence path for each visual criterion")
        f = Path(name).expanduser()
        require(
            f.is_absolute() and f.is_file() and f.stat().st_size > 0,
            "Evidence is missing or empty",
        )
        result[key] = {"path": str(f), "digest": file_hash(f)}
    return {
        "by": data["by"],
        "evidence": data["evidence"],
        "files": result,
        "at": now(),
    }


def next_step(s, version):
    for c in s["plan"]["checks"]:
        if "red" in c and c["name"] not in s["red"]:
            return "red " + c["name"]
    if s["issues"]:
        return "fix and document with append"
    try:
        require_checks(s, version)
    except ValueError:
        return "check"
    if "accept" not in s["verdicts"]:
        return "accept"
    if s["route"] == "full" and "review" not in s["verdicts"]:
        return "review"
    return "close"


def blockers(s, version):
    reasons = []
    if s["issues"]:
        reasons.append("Document the correction round with append")
    try:
        require_checks(s, version)
    except ValueError as exc:
        reasons.append(str(exc))
    for role in ["accept", "review"] if s["route"] == "full" else ["accept"]:
        report = s["verdicts"].get(role)
        if not report or report["version"] != version or report["pin"] != s["pin"]:
            reasons.append("Missing " + role + " for the current version")
            continue
        for item in report["files"].values():
            path = Path(item["path"])
            if not path.is_file() or file_hash(path) != item["digest"]:
                reasons.append("Evidence missing or altered " + str(path))
    return reasons


def run_tests(action, names, s, root, docs, folder, version):
    is_red = action == "red"
    checks = [c for c in s["plan"]["checks"] if not is_red or "red" in c]
    require(set(names) <= {c["name"] for c in checks}, "Unknown check name")
    wanted = [c for c in checks if not names or c["name"] in names]
    require(wanted, "No tests for this phase")
    if is_red:
        require(
            not any(c["name"] in s["red"] for c in wanted),
            "A RED is already recorded. Name only the pending checks",
        )
    else:
        for c in wanted:
            if "red" in c:
                require(
                    c["name"] in s["red"] and intact(s["red"][c["name"]]),
                    "Missing RED evidence for " + c["name"],
                )
    if is_red or version != s["version"]:
        invalidate(s)
    clear_verdicts(s)
    s["closed"] = None
    bucket = s["red" if is_red else "checks"]
    for c in wanted:
        bucket.pop(c["name"], None)
    save(folder, s)
    results = {}
    with lock(folder.parent):
        require(
            fingerprint(root, docs) == version, "The version changed while waiting for the turn"
        )
        for c in wanted:
            result = execute(root, folder, c, is_red)
            results[c["name"]] = result
            s["events"].append(
                {
                    "at": now(),
                    "op": action,
                    "name": c["name"],
                    "result": result,
                    "version": version,
                }
            )
            save(folder, s)
            if not result["ok"]:
                break
    output(results)
    verify_docs(s, docs)
    require(
        fingerprint(root, docs) == version,
        "The tree changed during the checks. Repeat on the final version",
    )
    if not is_red:
        s["version"] = version
    bucket.update({k: v for k, v in results.items() if v["ok"]})
    valid = len(wanted) == len(results) and all(v["ok"] for v in results.values())
    if not valid and not is_red and not names:
        s["issues"].append(
            {
                "by": "check",
                "at": now(),
                "reason": "Check failed: " + list(results)[-1],
                "ids": list(s["plan"]["criteria"]),
            }
        )
    save(folder, s)
    require(
        valid, "Unexpected result. Check the log and fix the cause"
    )


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for op in (
        "classify",
        "start",
        "status",
        "show",
        "red",
        "check",
        "review",
        "accept",
        "reject",
        "append",
        "change",
        "amend",
        "escalate",
        "close",
    ):
        sub = commands.add_parser(op)
        if op != "classify":
            sub.add_argument("id")
        if op in ("red", "check"):
            sub.add_argument("names", nargs="*")
    args = parser.parse_args()
    action = args.action
    if action == "classify":
        return output(classify(payload()))
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,80}", args.id), "Invalid ID")
    root = Path.cwd().resolve()
    docs = root / "docs" / "specs" / args.id
    require(docs.resolve() == docs, "The specification path must not use symlinks")
    bases = []
    for var in ("PROOFLOOP_HOME", "DV_HOME"):
        if os.environ.get(var):
            bases.append(Path(os.environ[var]).resolve())
    bases.append((Path.home() / ".local/state/proofloop").resolve())
    bases.append((Path.home() / ".local/state/desarrollo-verificado").resolve())
    seen = []
    for candidate_base in bases:
        if candidate_base not in seen:
            seen.append(candidate_base)
    bases = seen
    for candidate_base in bases:
        require(
            root not in candidate_base.parents and candidate_base != root,
            "The state directory must be outside the project",
        )
    run_id = signature(str(root))[:24]
    base = bases[0]
    if action != "start":
        for candidate_base in bases:
            if (candidate_base / "runs" / run_id / args.id / "state.json").is_file():
                base = candidate_base
                break
    folder = base / "runs" / run_id / args.id
    with lock(folder):
        db = folder / "state.json"
        if action == "start":
            p = payload()
            route = validate(p)
            require(
                not db.exists() and not docs.exists(), "Already exists. Use status and show"
            )
            s = dict(
                plan=p,
                contract=signature(p),
                red={},
                events=[],
                issues=[],
                closed=None,
                **route,
            )
            invalidate(s)
            record_doc(s, docs, render(p, route), True)
            save(folder, s)
            return output(
                dict(**route, docs=str(docs), state=str(folder), pin=s["pin"])
            )
        require(db.is_file(), "Task not found in this directory")
        s = json.loads(db.read_text())
        s["route"] = {"completa": "full", "corta": "quick"}.get(
            s.get("route"), s.get("route")
        )
        verify_docs(s, docs)
        if action == "show":
            print("\n\n---\n\n".join(x.decode() for _, x in load(docs)))
            return
        version = fingerprint(root, docs)
        candidate = signature([version, s["pin"]])
        p = s["plan"]
        if action == "status":
            return output(
                {
                    "route": s["route"],
                    "reasons": s["reasons"],
                    "docs": str(docs),
                    "state": str(folder),
                    "candidate": candidate,
                    "next": next_step(s, version),
                    "pin": s["pin"],
                    "version": version,
                    "red": list(s["red"]),
                    "checks": list(s["checks"]) if s["version"] == version else [],
                    "issues": s["issues"],
                    "pending": blockers(s, version),
                    "closed": bool(s["closed"] and not blockers(s, version)),
                }
            )
        if action in ("red", "check"):
            return run_tests(action, args.names, s, root, docs, folder, version)
        if action == "close":
            pending = blockers(s, version)
            require(not pending, " | ".join(pending))
            s["closed"] = {"at": now(), "version": version, "pin": s["pin"]}
            save(folder, s)
            return output(
                dict(
                    result="VERIFIED",
                    route=s["route"],
                    criteria=list(p["criteria"]),
                    **s["closed"],
                )
            )

        data = payload()
        s["closed"] = None
        if action in ("accept", "review"):
            require(not s["issues"], "A correction round is still pending")
            require_checks(s, version)
            report = validate_report(data, p, candidate)
            other = s["verdicts"].get("accept" if action == "review" else "review")
            if other and s["route"] == "full":
                require(
                    other["by"].strip().casefold() != report["by"].strip().casefold(),
                    "Full review and acceptance require different agents",
                )
            report.update(version=version, pin=s["pin"])
            s["verdicts"][action] = report
            s["events"].append({"op": action, **report})
        elif action == "reject":
            require(
                text(data.get("by")) and text(data.get("reason")),
                "Missing author or reason",
            )
            require(
                isinstance(data.get("ids"), list)
                and data["ids"]
                and set(data["ids"]) <= set(p["criteria"]),
                "Name the unmet criteria",
            )
            s["issues"].append({**data, "at": now()})
            invalidate(s)
        elif action == "append":
            refs = data.get("ids")
            require(
                text(data.get("summary"))
                and isinstance(refs, list)
                and refs
                and set(refs) <= set(p["criteria"]),
                "Provide the round ids and summary",
            )
            require(
                all(set(issue["ids"]) <= set(refs) for issue in s["issues"]),
                "Some issues are still untreated",
            )
            failures = "\n".join(
                "- " + i["by"] + " · " + i["reason"] for i in s["issues"]
            )
            record_doc(
                s,
                docs,
                "Correction · "
                + ", ".join(refs)
                + "\n\n"
                + now()
                + "\n\n"
                + failures
                + "\n\n"
                + data["summary"]
                + "\n",
            )
            s["issues"] = []
            clear_verdicts(s)
        elif action == "escalate":
            require(text(data.get("reason")), "Explain the complexity change")
            s["route"] = "full"
            s["reasons"].append(data["reason"])
            record_doc(
                s,
                docs,
                "Analysis escalation\n\n" + now() + "\n\n" + data["reason"] + "\n",
            )
            clear_verdicts(s)
        elif action in ("change", "amend"):
            require(
                text(data.get("source")) and "plan" in data,
                "Quote the requested change and provide the current plan",
            )
            new = data["plan"]
            route = validate(new)
            if action == "amend":
                require(
                    all(
                        new.get(k) == p.get(k)
                        for k in ("author", "criteria", "request", "ui", "exception")
                    ),
                    "A technical amendment cannot change requirements or exceptions",
                )
                original = {c["name"] for c in p["checks"]}
                require(
                    original <= {c["name"] for c in new["checks"]},
                    "Do not remove existing checks",
                )
            if s["route"] == "full":
                route["route"] = "full"
            require(
                not s["issues"],
                "Record the open round outcome before changing scope",
            )
            title = "Technical amendment" if action == "amend" else "Scope change"
            record_doc(
                s,
                docs,
                title
                + " · "
                + now()
                + "\n\n"
                + data["source"]
                + "\n\n"
                + render(new, route),
            )
            old = {c["name"]: c for c in p["checks"]}
            s["red"] = {
                c["name"]: s["red"][c["name"]]
                for c in new["checks"]
                if c["name"] in s["red"]
                and old.get(c["name"]) == c
                and all(
                    p["criteria"].get(k) == new["criteria"][k]
                    for k in c.get("covers", [])
                )
            }
            s.update(plan=new, contract=signature(new), **route)
            invalidate(s)
        save(folder, s)
        output({"recorded": action, "route": s["route"], "pin": s["pin"]})


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        re.error,
        subprocess.SubprocessError,
    ) as error:
        sys.exit("BLOCKED · " + str(error))
