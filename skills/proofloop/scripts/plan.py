"""Input contract and readable base rendering, without model calls."""

import json
import re
import shlex


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip()) and "\x00" not in value


def classify(facts):
    fields = {
        "understood": "uncertain behavior",
        "local": "cross-cutting change",
        "single_area": "multiple areas",
        "low_risk": "high risk",
    }
    require(
        isinstance(facts, dict)
        and set(facts) <= set(fields)
        and all(type(v) is bool for v in facts.values()),
        "Invalid classification factors",
    )
    reasons = [
        why if k in facts else "unconfirmed " + k
        for k, why in fields.items()
        if not facts.get(k)
    ]
    return {"route": "full" if reasons else "quick", "reasons": reasons}


def validate(plan):
    require(isinstance(plan, dict), "Expected a JSON object")
    for key in ("request", "findings", "design", "author"):
        require(text(plan.get(key)), "Missing " + key)
    require(
        set(plan)
        <= {
            "request",
            "facts",
            "findings",
            "design",
            "author",
            "criteria",
            "checks",
            "ui",
            "exception",
        },
        "Unknown keys in the plan",
    )
    route = classify(plan.get("facts", {}))
    criteria = plan.get("criteria")
    require(
        isinstance(criteria, dict)
        and criteria
        and all(re.fullmatch(r"S[1-9]\d*", k) and text(v) for k, v in criteria.items()),
        "Invalid acceptance criteria",
    )
    ui = plan.get("ui", [])
    require(
        isinstance(ui, list) and all(text(k) and k in criteria for k in ui),
        "UI criterion does not exist",
    )
    checks = plan.get("checks")
    require(isinstance(checks, list) and checks, "At least one check is required")
    names, covered, tdd = set(), set(), set()
    for c in checks:
        require(
            isinstance(c, dict)
            and set(c)
            <= {"name", "cmd", "passed", "red", "kind", "covers", "timeout", "report"},
            "Invalid check",
        )
        name, cmd = c.get("name"), c.get("cmd")
        require(
            text(name) and re.fullmatch("[a-z][a-z0-9_-]*", name) and name not in names,
            "Invalid or duplicate check name",
        )
        names.add(name)
        if "report" in c:
            r = c["report"]
            require(
                isinstance(r, dict)
                and set(r) == {"format", "path", "cases"}
                and c["kind"] == "test"
                and r["format"] in ("junit", "xcresult")
                and text(r["path"])
                and isinstance(r["cases"], list)
                and r["cases"]
                and all(text(x) for x in r["cases"]),
                "Invalid test report",
            )
            if r["format"] == "junit":
                require(
                    not r["path"].startswith("/") and ".." not in r["path"].split("/"),
                    "Use a report path relative to the project",
                )
            else:
                require(
                    r["path"] == "{run}.xcresult", "XCResult must use {run}.xcresult"
                )

        require(
            c.get("kind") in ("test", "build", "check", "lint"),
            "Unknown check kind",
        )
        require(
            isinstance(cmd, list) and cmd and all(text(k) for k in cmd),
            "Use cmd as a list of arguments",
        )
        limit = c.get("timeout", 1200)
        require(type(limit) is int and limit > 0, "Invalid timeout")
        refs = c.get("covers", [])
        require(
            isinstance(refs, list) and all(text(k) and k in criteria for k in refs),
            "Unknown criterion in " + name,
        )
        covered.update(refs)
        for key in ["passed", "red"] if "red" in c else ["passed"]:
            pattern = c.get(key)
            require(
                text(pattern)
                and not re.search(pattern, "", re.MULTILINE)
                and not re.search(
                    pattern, "0 tests\n0 passed\n0 failures", re.MULTILINE
                ),
                "Pattern too broad or missing in " + name,
            )
        if "red" in c:
            require(
                c["kind"] == "test" and refs and c["red"] != c["passed"],
                "RED requires a focused test and criteria",
            )
            tdd.update(refs)
    exceptions = plan.get("exception", {})
    require(
        isinstance(exceptions, dict)
        and all(text(x) for x in exceptions.values())
        and set(exceptions) == set(criteria) - tdd,
        "Justify each RED exception individually",
    )
    require(
        set(criteria) == covered | set(ui),
        "Some criterion has no test or UI validation",
    )
    return route


def render(p, route):
    rows = [
        "# Technical specification",
        "## Request",
        p["request"],
        ("Route " + route["route"] + ". " + ", ".join(route["reasons"])).strip(),
        "## Findings",
        p["findings"],
        "## Acceptance criteria",
    ]
    for key, desc in p["criteria"].items():
        rows.append(
            "- **"
            + key
            + "** "
            + desc
            + (" · UI required" if key in p.get("ui", []) else "")
        )
    rows.extend(["## Design and implementation", p["design"], "## Test plan"])
    for c in p["checks"]:
        rows.append(
            "### "
            + c["name"]
            + " · "
            + c["kind"]
            + " · "
            + (", ".join(c.get("covers", [])) or "integration")
        )
        rows.append("    " + shlex.join(c["cmd"]))
        rows.append("Expected passing evidence: " + c["passed"] + ".")
        if "report" in c:
            rows.append(
                "Required report: " + json.dumps(c["report"], ensure_ascii=False)
            )
        if "red" in c:
            rows.append("Expected failure before implementation: " + c["red"] + ".")
    for key, reason in p.get("exception", {}).items():
        rows.append("TDD exception for " + key + " · " + reason)
    return "\n\n".join(rows) + "\n"


def canonical(data):
    return json.dumps(
        data, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
