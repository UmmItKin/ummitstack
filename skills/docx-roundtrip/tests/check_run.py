#!/usr/bin/env python3
"""Usage: check_run.py scripts-dir temp-dir
"""
import json, os, subprocess, sys

scripts, temp = sys.argv[1], sys.argv[2]
sys.path.insert(0, scripts)
import layout


def P(d, name):
    """The path of a logical file in a run folder (see scripts/layout.py)."""
    return layout.at(d, name)


def touch(d, name):
    """Create an artifact of a fake run where a real run would put it; the root files get the root extension."""
    p = os.path.join(d, "x" + layout.ROOT[name]) if name in layout.ROOT else layout.at(d, name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write("x")


PHASES = json.load(open(os.path.join(scripts, "phases.json")))
_req = os.path.join(scripts, "gates-required.json")
REQ = tuple(json.load(open(_req))) if os.path.exists(_req) else ("fonts", "structure", "fidelity", "look")
HTML = any("report.html" in p["artifacts"] for p in PHASES)  # this skill's report phase also needs the HTML report
SKIP = ("run.json", "REPORT.md", "gates.json", "report.html")


def run(*args):
    return subprocess.run([sys.executable, os.path.join(scripts, "run.py"), *args], capture_output=True, text=True)


def check(name, folder, want_ok):
    ok = run("validate", folder).returncode == 0
    print(("PASS " if ok == want_ok else "FAIL ") + name)


def edit(folder, **changes):
    data = json.load(open(P(folder, "run.json")))
    data.update(changes)
    json.dump(data, open(P(folder, "run.json"), "w"))


d = f"{temp}/run1"
run("init", d, "--input", "x.docx")
print(("PASS " if run("phase", d, "reverse", "done").returncode != 0 else "FAIL ") + "a phase cannot be marked done without its artifact")

d = f"{temp}/run2"
run("init", d, "--input", "x.docx")
edit(d, run_status="complete")
check("a complete run with pending phases and no gates is an error", d, False)

d = f"{temp}/run3"
run("init", d, "--input", "x.docx")
run("finding", d, "add", "verify-look", "high", "tables", "cell text outside the table")
run("finding", d, "resolve", "F1", "accepted")
check("accepting a finding without a reason is an error", d, False)
run("finding", d, "resolve", "F1", "accepted", "the renderer cannot lay it out")
check("accepting a finding with a reason is allowed", d, True)

d = f"{temp}/run4"
run("init", d, "--input", "x.docx")
run("agents", d, "3")
check("more subagents than the budget is an error", d, False)

d = f"{temp}/run5"
run("init", d, "--input", "x.docx")
for p in PHASES:
    for name in p["artifacts"]:
        if name not in SKIP:
            touch(d, name)
json.dump({g: {"result": "pass"} for g in REQ}, open(P(d, "gates.json"), "w"))
print(("PASS " if run("report", d).returncode != 0 else "FAIL ") + "report refuses to close a run whose phases are not done and gates are not recorded")
for p in PHASES:
    if p["id"] not in ("report", "fix"):
        run("phase", d, p["id"], "done")
run("phase", d, "fix", "skipped", "no findings")
print(("PASS " if run("report", d).returncode != 0 else "FAIL ") + "report refuses until the gates are read into the run")
run("gates", d)
r = run("report", d)
print(("PASS " if r.returncode == 0 and json.load(open(P(d, "run.json")))["run_status"] == "complete" and os.path.exists(P(d, "REPORT.md")) else "FAIL ") + "report closes a proper run, writes REPORT.md and marks it complete")
if HTML:
    check("and a closed run without report.html does not validate", d, False)
    open(P(d, "report.html"), "w").write("<html></html>")
check("and the closed run validates", d, True)
run("finding", d, "add", "verify-look", "high", "tables", "x")
if HTML:
    print(("PASS " if not os.path.exists(P(d, "report.html")) else "FAIL ") + "and reopening removes the stale report.html")
print(("PASS " if json.load(open(P(d, "run.json")))["run_status"] == "in_progress" else "FAIL ") + "and a new finding reopens the complete run (found by the TLA+ model)")
edit(d, run_status="complete")
check("and forcing complete with a high finding open is an error", d, False)

d = f"{temp}/run6"
run("init", d, "--input", "x.docx")
for p in PHASES:
    for name in p["artifacts"]:
        if name not in SKIP:
            touch(d, name)
json.dump({**{g: {"result": "pass"} for g in REQ}, "fonts": {"result": "ok"}, "structure": {"result": "fail"}}, open(P(d, "gates.json"), "w"))
for p in PHASES:
    if p["id"] not in ("report", "fix"):
        run("phase", d, p["id"], "done")
run("phase", d, "fix", "skipped", "nothing to fix")
run("gates", d)
print(("PASS " if run("report", d).returncode != 0 else "FAIL ") + "report refuses to close a run with a failed gate (found by a cold-start test)")
run("finding", d, "add", "verify-structure", "med", "structure", "one link is not kept")
run("finding", d, "resolve", "F1", "accepted", "the user accepted losing the link")
r = run("report", d)
print(("PASS " if r.returncode == 0 else "FAIL ") + "and closes once an accepted finding with a reason covers that gate")
d = f"{temp}/run7"
run("init", d, "--input", "x.docx")
run("stop", d, "a gate failed and nobody could decide")
check("a stopped run is valid and says why", d, True)
print(("PASS " if os.path.exists(P(d, "REPORT.md")) else "FAIL ") + "and a stopped run still gets a REPORT.md")
edit(d, incomplete_reason=None)
check("and a stopped run without a reason is an error", d, False)

def completed(name, fonts="pass"):
    d = f"{temp}/{name}"
    run("init", d, "--input", "x.docx")
    for p in PHASES:
        for f in p["artifacts"]:
            if f not in SKIP:
                touch(d, f)
    json.dump({**{g: {"result": "pass"} for g in REQ}, "fonts": {"result": fonts}}, open(P(d, "gates.json"), "w"))
    run("finding", d, "add", "verify-look", "high", "tables", "x")
    run("finding", d, "resolve", "F1", "fixed")
    for p in PHASES:
        if p["id"] != "report":
            run("phase", d, p["id"], "done")
    run("gates", d)
    if fonts == "missing":
        return d
    run("report", d)
    assert json.load(open(P(d, "run.json")))["run_status"] == "complete", "setup did not complete"
    return d


for name, label, args in [
    ("c1", "recording gates again", ("gates",)),
    ("c2", "reopening a finding", ("finding", "resolve", "F1", "open")),
    ("c3", "changing the agent count", ("agents", "99")),
]:
    d = completed(name)
    run(args[0], d, *args[1:])
    print(("PASS " if json.load(open(P(d, "run.json")))["run_status"] == "in_progress" else "FAIL ") + label + " reopens a complete run (found by the TLA+ model)")


# missing fonts need the user's decision before the run can close
d = completed("f1", fonts="missing")
print(("PASS " if run("report", d).returncode != 0 else "FAIL ") + "report refuses to close a run with missing fonts and no recorded decision")
print(("PASS " if run("font", d, "maybe").returncode != 0 else "FAIL ") + "and a font decision must be substitute, installed or continue")
run("font", d, "substitute", "Corbel to a similar sans")
r = run("report", d)
print(("PASS " if r.returncode == 0 and "font decision: substitute" in open(P(d, "REPORT.md")).read() else "FAIL ") + "and closes once the decision is recorded, which the report states")
edit(d, font_decision=None)
check("and forcing a complete run with missing fonts and no decision is an error", d, False)

# the HTML report describes one closed run
if HTML:
    d = completed("h1")
    open(P(d, "report.html"), "w").write("<html></html>")
    run("stop", d, "stopped after closing")
    print(("PASS " if not os.path.exists(P(d, "report.html")) else "FAIL ") + "stopping a run removes its report.html")
    d = completed("h2")
    open(P(d, "report.html"), "w").write("<html></html>")
    run("font", d, "continue")
    print(("PASS " if not os.path.exists(P(d, "report.html")) else "FAIL ") + "a font decision on a closed run reopens it and removes report.html")
