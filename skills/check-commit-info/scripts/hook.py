#!/usr/bin/env python3
"""Usage: hook.py   (Claude Code PreToolUse hook for the Bash tool; reads the hook JSON on stdin)
Prints nothing for anything that is not a git commit. For a commit it prints a deny or ask decision,
or nothing to let it through once check.sh is clean and this staged tree and message were reviewed.
"""
import hashlib, json, os, re, shlex, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OPERATORS = set("();<>|&\n")
SKIP = {"{", "}", "!", "then", "do", "else", "env", "command", "time", "nohup", "exec"}
GIT_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
STAGERS = {"add", "rm", "mv", "reset", "restore", "stage", "apply", "checkout", "switch", "stash"}
STAGES = {"--all", "--include", "--only", "--patch", "--interactive"}
HEREDOC = re.compile(r"\$\(cat <<-?\s*(['\"]?)(\w+)\1[ \t]*\n(.*?)\n[ \t]*\2[ \t]*\n?\s*\)", re.S)
LONG_VALUE = {"--message", "--file", "--author", "--date", "--template", "--reuse-message", "--reedit-message",
              "--fixup", "--squash", "--trailer", "--cleanup"}


def decide(decision, reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision,
                                             "permissionDecisionReason": "check-commit-info: " + reason}}))
    sys.exit(0)


def without_data(command):
    """Drops comments and heredoc bodies, which are text and not commands. A body fed to a shell is kept."""
    out, quote, waiting, i, line = [], None, [], 0, 0
    while i < len(command):
        c = command[i]
        if c == "\\" and quote != "'":
            out.append(command[i:i + 2])
            i += 2
            continue
        if quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c == "#" and (i == 0 or command[i - 1] in " \t\n;&|("):
            end = command.find("\n", i)
            i = len(command) if end < 0 else end
            continue
        elif command.startswith("<<<", i):
            out.append("<<<")
            i += 3
            continue
        elif command.startswith("<<", i):
            m = re.compile(r"<<(-?)[ \t]*(['\"]?)([^\s'\";&|<>()]+)\2").match(command, i)
            if m:
                shell = re.search(r"(?:^|[\s;&|(/])(?:ba|z|da)?sh(?=\s|$)[^;&|]*$", command[line:i])
                if not shell:
                    waiting.append(m.group(3))
                out.append(m.group())
                i = m.end()
                continue
        elif c == "\n":
            out.append(c)
            i += 1
            while waiting:
                closing = re.compile(r"^\t*" + re.escape(waiting.pop(0)) + r"$", re.M).search(command, i)
                if closing:
                    i = closing.end() + 1
            line = i
            continue
        out.append(c)
        i += 1
    return "".join(out)


def segments(command):
    lex = shlex.shlex(command.replace("\\\n", " "), posix=True, punctuation_chars="();<>|&\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    words, redirect = [], False
    for token in lex:
        if token and set(token) <= OPERATORS:
            if "<" in token or ">" in token:
                if words and words[-1].isdigit():
                    words.pop()
                redirect = True
                continue
            if words:
                yield words
            words = []
        elif redirect:
            redirect = False
        else:
            words.append(token)
    if words:
        yield words


def find_commits(command, cwd):
    where, staged_here = cwd, False
    for words in segments(command):
        env = []
        while words and (words[0] in SKIP or re.match(r"[A-Za-z_]\w*=", words[0])):
            env.append(words.pop(0))
        if not words:
            continue
        if words[0] == "cd" and len(words) > 1:
            where = os.path.join(where, os.path.expanduser(words[1]))
            continue
        if os.path.basename(words[0]) != "git":
            continue
        i, repo, config = 1, where, []
        while i < len(words) and words[i].startswith("-"):
            if words[i] in GIT_VALUE and i + 1 < len(words):
                if words[i] == "-C":
                    repo = os.path.join(repo, os.path.expanduser(words[i + 1]))
                if words[i] == "-c":
                    config.append(words[i + 1])
                i += 1
            i += 1
        sub = words[i] if i < len(words) else ""
        if sub in STAGERS:
            staged_here = True
        elif sub == "commit":
            yield {"repo": repo, "args": words[i + 1:], "staged_here": staged_here,
                   "identity": any(e.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_")) for e in env)
                   or any(c.startswith(("user.", "author.", "committer.")) for c in config)}


def read_args(args, repo):
    info = {"messages": [], "stages": False, "amend": False, "author": False, "preview": False, "unreadable": False}
    i = 0

    def value(attached):
        nonlocal i
        if attached:
            return attached
        i += 1
        return args[i] if i < len(args) else ""

    def from_text(text):
        m = HEREDOC.fullmatch(text)
        if m:
            text = m.group(3)
        if ("$" in text or "`" in text) and not (m and m.group(1)):
            info["unreadable"] = True
        info["messages"].append(text)

    def from_file(name):
        try:
            if name == "-":
                raise OSError
            with open(os.path.join(repo, name), encoding="utf-8") as f:
                info["messages"].append(f.read())
        except (OSError, UnicodeError):
            info["unreadable"] = True

    while i < len(args):
        a = args[i]
        if a == "--":
            info["stages"] = info["stages"] or i + 1 < len(args)
            break
        if a.startswith("--"):
            name, _, attached = a.partition("=")
            v = value(attached) if name in LONG_VALUE else ""
            if name == "--message":
                from_text(v)
            elif name == "--file":
                from_file(v)
            elif name == "--author":
                info["author"] = True
            elif name == "--amend":
                info["amend"] = True
            elif name in STAGES:
                info["stages"] = True
            elif name in ("--dry-run", "--help"):
                info["preview"] = True
        elif a.startswith("-") and len(a) > 1:
            for k, flag in enumerate(a[1:], 1):
                if flag in "mFCct":
                    v = value(a[k + 1:])
                    if flag == "m":
                        from_text(v)
                    elif flag == "F":
                        from_file(v)
                    break
                if flag in "aiop":
                    info["stages"] = True
                elif flag == "h":
                    info["preview"] = True
                elif flag in "Su":
                    break
        else:
            info["stages"] = True
        i += 1
    return info


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)


def check(commit):
    info = read_args(commit["args"], commit["repo"])
    if info["preview"]:
        return None
    if commit["identity"] or info["author"]:
        decide("deny", "do not override the author or committer; git's configured identity is used as it is.")
    if info["amend"]:
        decide("deny", "do not amend. Make a new commit, or ask the user to amend it themselves.")
    if commit["staged_here"] or info["stages"]:
        decide("deny", "stage in one call, then commit in a separate call without -a or paths, so the staged files can be checked first.")
    if info["unreadable"] or not info["messages"]:
        decide("deny", "write the commit message literally with -m (no variables or command output) so it can be checked.")
    top = git(commit["repo"], "rev-parse", "--show-toplevel") if os.path.isdir(commit["repo"]) else None
    if top is None or top.returncode:
        decide("deny", "cannot tell which repository this commits in; use git -C with a literal path.")
    repo = top.stdout.strip()
    message = "\n".join(info["messages"])
    r = subprocess.run(["sh", os.path.join(HERE, "check.sh"), message], cwd=repo, capture_output=True, text=True)
    found = r.stdout.strip() or r.stderr.strip()
    if r.returncode not in (0, 2):
        decide("deny", "fix these before committing, and report only the kind and file:line:\n" + found)
    tree = git(repo, "write-tree")
    if tree.returncode:
        decide("deny", "the index cannot be read; resolve conflicts first.")
    seen = tree.stdout.strip() + " " + hashlib.sha256(message.encode()).hexdigest()
    record = os.path.join(repo, git(repo, "rev-parse", "--git-path", "check-commit-info-reviewed").stdout.strip())
    try:
        with open(record, encoding="utf-8") as f:
            reviewed = f.read().strip() == seen
    except OSError:
        reviewed = False
    if not reviewed:
        with open(record, "w", encoding="utf-8") as f:
            f.write(seen + "\n")
        stat = git(repo, "diff", "--cached", "--stat").stdout.rstrip()
        decide("deny", "the script found nothing, now check what you are doing before this commit. Staged:\n" + stat +
               "\n1. Read git diff --cached for phone numbers, private hostnames and school, employer or private project names."
               "\n2. Confirm these files and the message are what the user asked to commit, and that they asked."
               "\nIf all is well, run the same commit again. If not, stop and tell the user.")
    return found if r.returncode == 2 else None


def main():
    try:
        data = json.load(sys.stdin)
        command = data["tool_input"]["command"]
        cwd = data.get("cwd") or os.getcwd()
    except (ValueError, KeyError, TypeError):
        return
    if "commit" not in command:
        return
    command = without_data(command)
    try:
        commits = list(find_commits(command, cwd))
    except ValueError:
        if re.search(r"\bgit\b[^\n;&|]*\bcommit\b", command):
            decide("deny", "this command cannot be parsed; commit with a plain git commit -m \"message\".")
        return
    if len(commits) > 1:
        decide("deny", "make one commit per call, so each one is checked.")
    try:
        for commit in commits:
            asked = check(commit)
            if asked:
                decide("ask", asked)
    except Exception as e:
        decide("deny", f"the check itself failed ({type(e).__name__}); tell the user before committing.")


if __name__ == "__main__":
    main()
