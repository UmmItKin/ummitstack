#!/usr/bin/env python3
"""Usage: make_fixtures.py DIR
Writes small skill folders with known properties for tests/run.sh."""
import os, sys

root = sys.argv[1]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def make(name, desc, body, disable=False, fmname=None, extra=(), test="pass"):
    d = os.path.join(root, name)
    fm = "---\nname: %s\ndescription: %s\n" % (fmname or name, desc)
    if disable:
        fm += "disable-model-invocation: true\n"
    fm += "---\n"
    write(os.path.join(d, "SKILL.md"), fm + body)
    for rel, content in extra:
        write(os.path.join(d, rel), content)
    if test:
        t = os.path.join(d, "tests", "run.sh")
        write(t, "#!/bin/sh\n" + ("echo 'passed 0, failed 1'\nexit 1\n" if test == "fail" else "echo 'passed 1, failed 0'\n"))
        os.chmod(t, 0o755)


BODY = """# Demo check

1. Read the input.
2. Run the check.
3. Report the result.

```sh
echo ok
```

If the check fails, exit 1 with the error.

For example, run it on a file.

See `references/notes.md` for the details.
"""
GOOD = "Use when the user asks to demo the skill, such as run the demo. Runs a demo check and reports the result."
NOREF = BODY.replace("See `references/notes.md` for the details.\n", "")

make("good", GOOD, BODY, extra=[("references/notes.md", "Notes.\n")])
make("nowhen", "Run a demo check and report the result.", BODY, extra=[("references/notes.md", "Notes.\n")])
make("explicit", "Toggle the demo mode. /demo on or /demo off.", BODY, disable=True, extra=[("references/notes.md", "Notes.\n")])
make("badname", GOOD, BODY, fmname="wrong", extra=[("references/notes.md", "Notes.\n")])
make("xml", "Use when the user asks for <topic>. Runs the demo.", BODY, extra=[("references/notes.md", "Notes.\n")])
make("yamlbad", "Use when: the user asks for a demo. Runs the demo.", BODY, extra=[("references/notes.md", "Notes.\n")])
make("readme", GOOD, BODY, extra=[("references/notes.md", "Notes.\n"), ("README.md", "# Readme\n")])
make("glyph", GOOD, BODY + "\n" + chr(0x2014) + "\n", extra=[("references/notes.md", "Notes.\n")])
make("homedir", GOOD, BODY + "\nSee /home/" + "tester" + ".\n", extra=[("references/notes.md", "Notes.\n")])
make("email", GOOD, BODY + "\nContact user" + "@" + "private.invalid.\n", extra=[("references/notes.md", "Notes.\n")])
make("norefs", GOOD, NOREF, extra=[("references/notes.md", "Notes.\n")])
make("long", GOOD, BODY + "\n" + "word " * 5100, extra=[("references/notes.md", "Notes.\n")])
make("badtests", GOOD, BODY, extra=[("references/notes.md", "Notes.\n")], test="fail")
make("notests", GOOD, BODY, extra=[("references/notes.md", "Notes.\n")], test=None)

d = os.path.join(root, "badfront")
write(os.path.join(d, "SKILL.md"), "# No frontmatter\n\n1. Read.\n2. Check.\n```sh\necho ok\n```\nIf it fails, exit 1.\n")
print(f"fixtures written to {root}")
