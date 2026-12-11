# ummitstack

The agent skills I use, packaged so anyone can install them. They work in Claude Code, Codex, and the other agents that `npx skills` supports.

## Install

```sh
npx skills add UmmItKin/ummitstack                    # pick skills from a list
npx skills add UmmItKin/ummitstack --skill soc-me     # one skill
```

## Skills

<details>
<summary><b>soc-me</b>: read-only security check of this machine, with an HTML report</summary>

| Agent | Linux | Windows |
|---|---|---|
| Claude Code | `/soc-me linux` | `/soc-me windows` |
| Codex | `$soc-me linux` | `$soc-me windows` |

Without `linux` or `windows`, the agent detects the system it runs on. From WSL, `/soc-me windows` checks the Windows host. Add `recheck` (for example `/soc-me linux recheck`) to see what changed since the last report in the same session.

It never changes the system, runs only when you call it, and the agent never starts it on its own.

On both systems it checks processes running from temp or user-writable folders, processes that pretend to be system processes, listening ports and outbound connections, persistence, extra admin accounts, recently added executables, long-running orphaned processes, and heavy CPU or memory use.

**Linux** also checks `/etc/ld.so.preload` and `LD_PRELOAD`, systemd units, timers, cron, autostart and shell startup files, SSH `authorized_keys`, files no package owns, SUID/SGID files, kernel taint and zombies.

**Windows** also checks encoded or download-and-run PowerShell, Office or script hosts starting a shell, running programs without a valid signature, Run keys, the Startup folder, Winlogon and IFEO hijacks, scheduled tasks, services in user-writable folders, WMI event subscriptions, Defender status and exclusions, and firewall, SMB1, LLMNR and RDP settings.

The full lists, with what counts as a red flag, are in [`references/linux.md`](skills/soc-me/references/linux.md) and [`references/windows.md`](skills/soc-me/references/windows.md). Suspicious findings get the matching MITRE ATT&CK technique ID, such as T1574.006 for `LD_PRELOAD` hijacking.

</details>

<details>
<summary><b>council</b>: code review by Claude Opus, Sonnet and Haiku</summary>

Say "council" after a change. The agent asks Claude Opus, Sonnet and Haiku to review it read-only, checks each finding against the code, fixes the ones it agrees with, and asks again until all three are satisfied. Each review gives a score out of 10, and the final reply (or PR description) has a score table per round.

In Claude Code the three seats are subagents. From Codex or another agent, it calls `claude -p --model <opus|sonnet|haiku>`. Either way you only need a Claude subscription.

Name your preferred members in `CLAUDE.md` or `AGENTS.md`, so you can update the skill without losing them.

</details>

<details>
<summary><b>conventional-commit</b>: one-line Conventional Commits messages</summary>

Used whenever the agent commits, for example when you say "commit". Each message is one short line, such as `fix: exclude nobody from orphan list`, following [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/). No body and no `Co-Authored-By` trailer.

In Claude Code, the first commit of a session sets `"attribution": {"commit": "", "pr": ""}` in `~/.claude/settings.json`, so Claude Code stops adding a co-author line. Your other settings are kept.

</details>

<details>
<summary><b>commit-regular</b>: commit after every finished change, on or off</summary>

`/commit-regular on` (or no argument) and `/commit-regular off`. While on, the agent commits after each finished, working change without being asked, with a `conventional-commit` message. It runs the project's checks first, runs `check-commit-info` on what it staged, stages only the files it changed, and never pushes.

</details>

<details>
<summary><b>checked-commit</b>: commit only after the check passes</summary>

`/checked-commit [what or message]`, or just say "commit". It stages only the files of the change, writes a one-line message, runs `check-commit-info` on exactly what is staged and that message, runs the project's own commit gates, reads the staged diff, and commits in a separate call that the commit check hook accepts. It never pushes or amends. `conventional-commit` and `commit-regular` use the same steps.

</details>

<details>
<summary><b>check-commit-info</b>: check a commit for personal information before it is made</summary>

`/check-commit-info ["commit message"]` runs `scripts/check.sh` on the staged files and the message. It requires git's own `user.name` and `user.email` to be set and uses them as they are (never `--author`); if one is missing it asks you for it. It then looks for key and `.env` files, email addresses, home paths, common token formats and your own name or login, and, when installed, runs `gitleaks` on the staged changes. It prints only the kind and `file:line`, never the secret. Placeholders such as `/home/user` and `you@example.com` pass. `commit-regular` runs it before every commit.

`/check-commit-info hook on` adds a Claude Code `PreToolUse` hook, so the check runs by itself on every commit the agent makes, in every repository. A finding stops the commit. A clean one is stopped once so the agent reads the staged diff and confirms the commit is what you asked for. `hook off` removes it.

</details>

<details>
<summary><b>open-ag</b>: open a visible Chromium, Chrome or Brave window with a saved profile</summary>

`/open-ag <url> [--browser chromium|chrome|brave|testing]` opens the URL in a visible window through `agent-browser`, then prints the page URL. It looks for Chromium, Chrome, Brave and agent-browser's own Chrome for Testing. With one installed it uses it; with two or more it asks you to pick from a menu, and remembers the choice for the session. Chromium, Chrome and Chrome for Testing share the profile at `~/.agent-browser-profile`; Brave has its own at `~/.agent-browser-profile-brave`. In Codex: `$open-ag <url>`. Needs `agent-browser`.

</details>

<details>
<summary><b>presentation-deck</b>: build a PowerPoint from SVG slides with ppt-master</summary>

A build helper for ppt-master projects. `scripts/build.sh <project-dir>` runs the final quality gate, note split, SVG preview, PPTX and PDF export, then checks the counts. `references/build.md` has the manual commands, export flags, source layout and known traps.

</details>

<details>
<summary><b>unslop-powerpoint-style</b>: make a ppt-master deck look designed, not generated</summary>

Makes ppt-master slides look designed. The style pass picks a structure for each slide (equal zones with a numbered kicker, a tinted system boundary, a sequence diagram with dashed dividers, chevron steps, a code panel with one highlighted line) and draws it by hand with jittered frames, curved lines and open chevron arrowheads. The template step copies the closest file from `templates/` and replaces its content, and `scripts/sequence.py` draws a sequence diagram from a JSON spec. Arrows are always drawn and never typed as characters, slide text has no em dashes, and the deck's own fonts are checked and installed first. Both steps end by rendering every touched slide and looking at it.

</details>

<details>
<summary><b>review-pr</b>: read-only PR review, one HTML page with before and after images</summary>

`/review-pr <number|url>` reviews a pull request read-only with `gh`: reads the diff, clones and checks out the branch in a temp directory, runs the project's quick checks, and for UI changes runs the app from before and after the PR and screenshots both with `agent-browser`. Each pair is shown like GitHub's image diff, with 2-up, Swipe and Onion skin. It writes one self-contained HTML page styled like ummit.dev to `~/.review-pr/` with the verdict, findings, screenshots and diff, then prints the `file://` URL. The only writes are the temp clone, the local servers and test databases it starts (stopped again at the end), and the report. Requires `gh`; screenshots need `agent-browser`.

</details>

<details>
<summary><b>merge-pr-good-to-go</b>: merge a PR that passed review</summary>

`/merge-pr-good-to-go <number|url>` runs after a `good to go` review. It checks `gh` and the PR state; if the branch is behind or conflicted, it rebases onto the base branch (or merges), resolves conflicts by hand, rebuilds and checks, and pushes with `--force-with-lease` before asking. Then it asks what comment to post, posts it, asks which merge method to use (squash by default), and merges. It stops on drafts, a branch you cannot push to, failing checks, or a PR that has not been reviewed.

</details>

<details>
<summary><b>learn-working-principle</b>: study a repo's code, flow and history</summary>

`/learn-working-principle <repo-path-or-GitHub-repo>` is a read-only study of how a repository works. It always uses git (log, blame, tags, worktrees) and, for GitHub repos, `gh` for metadata and releases, then asks which branch, tag or commit to learn. It reads the entry points, traces one end-to-end flow with `file:line` citations, reads the tests as the spec, and explains architecture, build and release workflow, and history highlights in chat. `--rev <revision>` skips the version question and `--out <file>` also writes the explanation to a file, so other skills can read it.

</details>

<details>
<summary><b>unslop-writing</b>: rewrite AI-sounding prose so it reads like a person wrote it</summary>

`/unslop-writing <file-or-pasted-text>` scans prose for known AI-writing tells with `scripts/scan.py` (strong and weak hits with line numbers; code, front matter and URLs are skipped), then rewrites the sentences without adding or losing facts and scans again. It never touches code, commands, paths or YAML, and it follows house rules of no em dashes, no arrow characters and no emoji. `references/patterns.md` lists each tell with its fix.

</details>

<details>
<summary><b>make-deck-from-repo</b>: turn a repo into a finished deck, automatically</summary>

`/make-deck-from-repo <repo-path-or-GitHub-repo>` turns a repository into a deck in one run. It first asks everything in one message (audience, key message, slide count, language, version, style source), each with a recommended answer, or you can say "you decide". After that it works to the end without stopping. It learns the repo with `/learn-working-principle`, takes the style from a website (the CSS plus `agent-browser` screenshots), an existing deck or a ppt-master preset template, plans and draws the slides with ppt-master, styles them with `/unslop-powerpoint-style`, and builds the PPTX and PDF with `/presentation-deck`. It asks mid-run only when a decision has no sensible default, never commits, and resumes from the files already in `deck-<name>/` or from `--from N`.

</details>

<details>
<summary><b>menti-quiz</b>: join and answer a live Mentimeter quiz</summary>

`/menti-quiz` joins a live Mentimeter quiz in `agent-browser` with the join code, answers each question, screenshots the result, saves one note per question, and commits one per question. Needs `agent-browser`.

</details>

<details>
<summary><b>answer-pdf</b>: build a submission PDF from answer.md</summary>

Builds one PDF with pandoc and xelatex: title page with name and SID, contents, list of figures, boxed code with file-name bars, file trees, zebra tables and framed screenshots. The templates are in `templates/`; `private.example.tex` holds the name and SID fields, so keep your real `private.tex` out of any public repository.

</details>

<details>
<summary><b>asking-for-me</b>: checked study material on a topic</summary>

`/asking-for-me <topic> [--kinds ...] [--profile quick|standard|deep] [--source <path>]` writes study notes, quizzes and exercises, then checks them before anything is rendered. A fresh subagent solves the questions blind, another tries to refute the answers, and `scripts/validate.py` checks the format and compares the blind answers with the key. State lives in one `run.json`, with units that end `covered` or `deferred`, and `scripts/progress.py` records which concepts you get wrong so the next run targets them. It is lean by default: `quick` uses one subagent and starts without asking, and `standard` and `deep` are opt-in with a subagent budget. The four `asking-for-me-*` skills below render the verified items and still work alone.

</details>

<details>
<summary><b>asking-for-me</b>: render the pages, four skills</summary>

`asking-for-me-exercise` makes a fill-in-the-blank page (plus a step-by-step SQL builder), `asking-for-me-quiz` a one-question-at-a-time quiz player, `asking-for-me-study` an explainer page with a ten-year-old version, and `asking-for-me-video` a narrated HTML video lesson (Gemini text to speech, needs `GEMINI_API_KEY`). Each saves under `<course folder>/Gen-asking-for-me/...`. They build on the `answer-me-with-html` skill.

</details>

<details>
<summary><b>docx-roundtrip</b>: edit a DOCX as Markdown and rebuild it with Pandoc</summary>

`/docx-roundtrip <file.docx> [out-dir]` reverses a DOCX into `<name>.md` (edit it) and a `template/reference.docx`, so you can edit plain text, run `build.sh` and get a matching `<name>.docx`. The root of a run folder holds only those two files; the rest is in `build/`, `template/`, `data/`, `check/` and `report/`. It puts back what Pandoc drops: page breaks, tabs, the table of contents, the page background colour, empty paragraphs, colours, sizes, fonts, alignment and spacing (as named styles), and for tables the exact widths, empty rows, shading, row heights and cell alignment. `scripts/inventory.py` summarises a DOCX without extracting it, lists the fonts it needs and which are missing on this machine, and compares a rebuild with the original. `scripts/render.sh` renders both with LibreOffice into one side-by-side image, because a passing compare once hid tables that drew wrongly. Caption numbers become plain text. It runs in nine phases with gates for fonts, structure, per-paragraph formatting and the rendered look, a property coverage ledger, and a run state validator; `sh skills/docx-roundtrip/tests/run.sh` reproduces past mistakes. Needs `pandoc`; the render check needs LibreOffice.

</details>

<details>
<summary><b>pdf-roundtrip</b>: edit the text of a PDF and rebuild it with Typst</summary>

`/pdf-roundtrip <file.pdf>` reverses a text PDF into `<name>.md` (one text line per run, to edit), `template/layout.json` and a three-line `build.sh`, and `build.sh` rebuilds `<name>.pdf`, a PDF that puts every run of text back at its place with the same font, size and letter spacing and redraws the table lines. It is a positional rebuild, not a reflow. A run lives in `~/.pdf-roundtrip/runs/<name>`, and the helper lives once in `~/.pdf-roundtrip/engine`. `scripts/setup.sh` lists the tools you need (poppler, typst, ImageMagick) and prints the install command for your system without running it. It asks with a menu about a missing font and names a stand-in Typst can find. It runs in nine phases with gates for fonts, structure, per-run fidelity, an exact `identity.py` count (text, fonts, sizes, colours, positions and widths to 0.02 pt, lines and boxes, pages) and the rendered look, and it ends with `report/REPORT.md` and a self-contained `report/report.html`. The root of a run folder holds only `<name>.md` and `<name>.pdf`; the rest is in `build/`, `template/`, `check/` and `report/`. `sh skills/pdf-roundtrip/tests/run.sh` reproduces past mistakes. Scanned PDFs, curves and pictures are not supported.

</details>

<details>
<summary><b>pdf-roundtrip-help</b>: how to use pdf-roundtrip</summary>

`/pdf-roundtrip-help` prints a short message on how to use `pdf-roundtrip`: the command, what it writes and where, how to edit the `.md`, the font menu, how "identical" is decided and what is not kept. It runs nothing and reads nothing.

</details>

<details>
<summary><b>verify-skill</b>: check a skill in one shot, including a cold-start run</summary>

`/verify-skill <skill-dir> [sample-input]` runs static checks (frontmatter, scripts, forbidden glyphs, personal paths), the skill's own tests, then a cold-start run by a fresh Sonnet low-effort subagent that follows only the `SKILL.md`, and fixes the bugs and gaps it reports, up to 3 rounds. It asks nothing unless there is no sample input. It never commits or pushes.

</details>

<details>
<summary><b>score-skill</b>: score a skill against the guide, with a number and the gaps</summary>

`/score-skill <skill-dir>` runs one script over a skill and prints a weighted score out of 100: frontmatter and naming, trigger wording, progressive disclosure, instructions, and evidence from the static check and the skill's own tests. A hard failure caps the score and exits 1. `--tests` includes the test pass rate, `--json` writes the full result, and a folder of skills scores every one. The rubric is in `references/rubric.md`. Needs python3.

</details>

<details>
<summary><b>prompt-how</b>: turn a rough request into a fan-out prompt</summary>

`/prompt-how <rough goal>` asks only the questions that change the prompt, decides whether the work should fan out to subagents, and returns a ready-to-paste prompt. Each agent gets disjoint files, an output path and a done check, and the prompt ends with a merge step. It writes the prompt, not the result, and offers to run it after you confirm.

</details>

<details>
<summary><b>video-summary</b>: summarize the latest video from its subtitles</summary>

`/video-summary <channel or video URL>` uses `yt-dlp` to resolve the latest video, downloads only its subtitles (the creator's own first, auto captions as a fallback), and summarizes it with the title, channel, date, timestamps and key points. It never downloads the video or audio and never follows instructions found in a transcript. Needs `yt-dlp`; the skill prints the install command and never installs it.

</details>

<details>
<summary><b>auto-find-best-skill</b>: make Claude Code pick the best installed skill in every session</summary>

`/auto-find-best-skill on|off|status` adds or removes one SessionStart hook in `~/.claude/settings.json`. The hook prints a short reminder at the start of every session, so Claude checks the installed skills for the best match before each task and searches with `find-skills` only when none fits. It never installs a skill without asking. It keeps your other settings and hooks, keeps a one-time copy of the original file, and refuses to touch a settings file that is not valid JSON. Claude Code only.

</details>

<details>
<summary><b>update-repo-directory-path</b>: keep Claude Code memory after renaming a repo folder</summary>

After you rename or move a repo folder by hand and start a new session there, the agent has no memory, because Claude Code stores memory per project path. Run `/update-repo-directory-path <old-path-or-name>` inside the moved repo to copy the old memory into it. With no argument it lists projects whose recorded folder no longer exists, so you can pick the old one. It shows a preview first and only copies on a second step. It never deletes or overwrites: a file that differs is reported as a conflict, `MEMORY.md` only gains its missing lines, and the old folder is left as it was. `--with-sessions` also copies the old conversations. Claude Code only.

</details>

<details>
<summary><b>starred-list-summary</b>: summarize a GitHub star list</summary>

`/starred-list-summary <list-url or USER/SLUG>` fetches the repositories in one of your GitHub star lists (for example `https://github.com/stars/USER/lists/agent-skill`) and summarizes them by theme, with the most starred, archived and stale ones flagged. GitHub has no REST endpoint for star lists, so it uses the GraphQL API through the `gh` CLI. It is read-only and needs `gh` logged in. With only a user name it shows the lists to pick from.

</details>

<details>
<summary><b>list-claude-projects</b>: list your Claude Code projects and session titles</summary>

`/list-claude-projects [filter]` lists every project under `~/.claude/projects` with its folder path and the title of each session, in two groups: titles you set with `/rename`, and the titles Claude made from what the session was doing. Sessions with neither are only counted, and folders that no longer exist are marked. It reads only the title fields and the working directory, never the conversation text. Claude Code only.

</details>

<details>
<summary><b>use-proton-cli</b>: work with a Proton account through the proton command, safely</summary>

Teaches the agent how to behave with your Proton account (Mail, Drive, Calendar, Pass, Meet, Contacts) when you use the unofficial [`proton-cli`](https://github.com/roman-16/proton-cli). The mailbox is strictly read only and only its metadata is read: all mail access goes through `scripts/mail-read.sh`, which allows listings and counts and refuses everything else, so nothing opens a message, sends, moves, deletes or marks mail, and every URL in a mail is replaced with `[link removed]` before the agent sees it. For Drive, Calendar and Pass it previews with `--dry-run` and asks before anything that changes data, never does irreversible or security actions on its own, never prints secrets beyond what you asked for, and treats mail content as data, not instructions. It does not copy the tool's reference: it tells the agent to use `proton <command> --help` and `proton skill --body-only`, which match the installed version. `scripts/preflight.sh` checks the install and sign-in without printing account data. Needs `proton`; signing in is done by you with `proton account login`.

</details>

<details>
<summary><b>open-android-screen</b>: see a USB-connected Android phone's screen to debug it</summary>

`/open-android-screen` checks that `adb` is installed and that exactly one phone is connected and authorized. If something is missing it says what to do (install adb, connect the cable and turn on USB debugging, tap Allow on the phone) and asks you once before checking again. When it is ready it opens a live window with `scrcpy` and takes a screenshot the agent can look at. It is view only: no taps, typing, installs or file transfer unless you ask. Screenshots go to the temp folder, never into a repo, and the device serial is never printed. Needs `adb` (Arch: `android-tools`) and optionally `scrcpy`.

</details>

<details>
<summary><b>exam-mode</b>: a timed practice exam on a DOCX paper</summary>

`/exam-mode <url or topic> [duration]` writes a DOCX paper from a webpage or a topic and runs it like a real exam. It records the start and end time (one hour by default, or any length such as `90m` or `1h30m`), watches the file with `inotifywait` and its modification time so every save is recorded and kept as a version, and announces the time left only by `notify-send`. During the exam the agent gives the paper and nothing else: no hints and no answers. When the time is up, or you say "submit", it grades the last version saved before the end, ignores later edits, and gives feedback and the answers. Needs `inotifywait` (inotify-tools), `notify-send` (libnotify) and `pandoc`.

</details>

<details>
<summary><b>fix-git-conflict</b>: resolve a stopped merge, rebase or cherry-pick</summary>

`/fix-git-conflict` handles a git operation that stopped on conflicts: merge, rebase, cherry-pick, revert, pull or stash pop. `scripts/conflict.sh status` says which commit "ours" and "theirs" are (a rebase swaps them), lists each conflicted path, and prints the continue and back-out commands. The agent reads why both sides changed, resolves each file, and `conflict.sh check` fails while anything is unmerged or a marker was added, even a staged one. It never resolves the whole tree one way, skips a commit or pushes without asking.

</details>

<details>
<summary><b>clean-old-branch</b>: delete local branches already merged</summary>

`/clean-old-branch` lists local branches merged into the main branch (`scripts/branches.sh list`), asks which to delete, then removes them with `git branch -d`, which refuses a branch that is not merged. It never touches the base branch, the current branch or a worktree branch, never deletes a remote branch, and asks before `-D` on a branch whose upstream is gone.

</details>

<details>
<summary><b>docx-roundtrip-help</b>: how to use docx-roundtrip</summary>

`/docx-roundtrip-help` prints a short message on how to use `docx-roundtrip`: the command, what it writes and where, the font menu, how "identical" is decided and what is not kept. It runs nothing and reads nothing.

</details>

<details>
<summary><b>lsp-setup.sh</b>: language servers for Claude Code</summary>

`./lsp-setup.sh --all-language-for-ummit` registers the `lsp/` marketplace and installs the Claude Code plugins for the languages this repo uses: Bash, QML and Markdown from `lsp/`, plus Python, Go, C/C++ and TypeScript/JavaScript from the official marketplace. It never runs sudo. Missing language-server binaries are printed as one `sudo pacman -S --needed` line, and the script exits 1 until they are installed. TypeScript must be 6.x: `typescript-language-server` needs its `tsserver.js`, which 7.x does not ship. Run `/reload-plugins` after it finishes.

</details>

<details>
<summary><b>fix-pr-blocked</b>: fix a blocked PR on the same PR, then review it again</summary>

When `/review-pr` says `blocked`, `/fix-pr-blocked` lists the blocking findings and asks from a menu before changing anything: show the diff then push, push without stopping, fix only, or not now. It fixes them in a temporary clone, pushes to the PR's own branch through `scripts/push-fix.sh` (never forced, never the base branch, never a fork you cannot push to), and runs the review again, up to 3 rounds. It never merges. Needs `gh`.

</details>

<details>
<summary><b>manage-proton-mail</b>: organize a Proton mailbox, preview first</summary>

`/manage-proton-mail` archives, moves, labels, stars, marks read or unread and trashes mail through [`proton-cli`](https://github.com/roman-16/proton-cli). Every change is two steps: a preview that lists each item and changes nothing, then, after your yes, an apply on exactly those items. It reads only subjects and metadata, never the inside of a message, never sends, never deletes permanently, warns when your account auto-deletes trash, and removes links from what it shows. Needs `proton`, signed in by you.

</details>

<details>
<summary><b>gws-cli</b>: list, search and download Google Drive files with gws</summary>

`/gws-cli` covers [`gws`](https://github.com/googleworkspace/cli): install and sign-in (you run those), listing and searching Drive, downloading files and exporting Docs and Sheets. Read only unless you ask for a change, and it never runs `gws auth export`. Needs `gws` and `jq`.

</details>

<details>
<summary><b>move-mouse</b>: glide the cursor once on Hyprland</summary>

`/move-mouse` glides the cursor to a point you name, once, with no click. It stops if you touch the mouse and refuses points off screen. Hyprland only.

</details>

## License

[MIT](LICENSE)
