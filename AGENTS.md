# Agent rules — YUDX Klipper Config Gen

These rules are mandatory for every agent session in this repository.

These rules apply to every CNCTrix repository, present and future, and to its
checkout under `G:\Projects`. The shared set is `AGENTS-TEMPLATE.md` in
`CNCTrix/CNCTrix`; this file may add rules for this project, never weaken them.

## 1. Work only in the GitHub repository

- Every project on this PC lives under `G:\Projects\`. The working clone for this
  repository is `G:\Projects\YUDX Klipper Config Gen`.
- Never reference, search for, read, or write machine-specific paths outside
  `G:\Projects`. In particular, the OneDrive copy
  `%USERPROFILE%\OneDrive\Documents\Default Project` is retired (user direction,
  2026-12-07) and must not be used for any session, edit or commit.
- Work exclusively against the GitHub repository that is the current workspace.
- Pull from `origin` before starting and push every committed change, so the
  `G:\Projects` checkout and GitHub stay in step.
- The only source of truth is the tracked repository and `origin`. Use `git`
  and `gh` for status, history and pushes. If `gh` or a token is unavailable,
  use `git` and the public GitHub API for reads.
- Do not assume untracked local folders exist. Rebuild work from tracked files.

## 2. Start every session with PROGRESS.md

- Before answering, planning, or editing any file, read `PROGRESS.md` in the
  repository root.
- Treat it as the current state record. If it conflicts with chat memory or an
  old summary, trust `PROGRESS.md`.

## 3. End every turn by updating and publishing

- Update `PROGRESS.md` in place with any new verified facts, decisions, bugs,
  or next steps. Keep it under 300 lines (user direction, 2026-12-13; it was
  200).
- Tags stay on one commit; do not move them. Documentation fixes go to the page
  on `main`; only a change to the settings themselves earns a new tag.
- Do not ask the user for permission for work the user already asked for. Pick
  the option that fits this repository, say which one you picked in the final
  message, and continue in the same turn. Ask only when a step cannot be undone,
  needs a secret, would move or replace a frozen tag, or when two choices
  change the machine the user will build. Do not list options when the answer is
  clear.
- Stage all changed tracked files, commit with a clear descriptive message,
  and push to `origin` on the current branch.
- If nothing changed, verify the tree is clean and do not create an empty
  commit.
- Never commit secrets, personal UUIDs, Wi-Fi credentials, or downloaded user
  configs from `Printer Config Converter/my_printer/`.
- If a push fails, report the exact error and retry once only if it is safe.

## 4. Working alongside other agents

- Pull from `origin` before starting any task so you work on the latest shared state.
- Keep one topic per commit. Do not mix unrelated changes into a single commit.
- Never force-push. If a push is rejected, stop and report it; do not rewrite shared history.
- Treat `PROGRESS.md` as the shared handoff between agents. Record what you verified, what changed, and the exact next step there before finishing.

## 5. Code and verification rules

- Do not change source or config files unless the user asks.
- Klipper gcode macro templates use single-brace `{ ... }` expressions, not
  `{{ ... }}`. Check that macro bodies compile with
  `jinja2.Environment('{%', '%}', '{', '}')` before changing config files.
- Treat `.github/workflows/virtual-test.yml` as the verification gate for
  config changes. Read failures from its check-run annotations — full logs
  are sign-in gated — and do not call a config verified until a run is green.
- Do not claim physical validation from simulation. Say what was and was not
  tested.
- Point help questions to `docs/troubleshooting.md`.
- Do not add packaged download/archive files or invitation material to this
  repository (user direction, 2026-12-21).

## 6. Documentation rules

- `docs/getting-started.md` ("Start here") is every reader's single entry point.
  Keep it in build order: assemble, wire, flash, install, test. It is linked
  from `README.md`.
- Do not put prices in the repository. They vary by region, seller and kit;
  link the seller's listing instead.
- Do not invent hardware steps. The mechanical build, STLs, bill of materials
  and assembly guide live upstream in `dumplinglab/YUDX-tool-changer`; link it
  rather than restating it.
- Keep unrelated material out of tracked files: no personal notes, no other
  projects, no agent experiments. `PROGRESS.md` is the only running log, and it
  is about this package.
- Every macro name, argument and default in the docs must match
  `toolchanger/*.cfg` and `optional/`; every file path, link and heading anchor
  must resolve. Re-check them when files move or are renamed, and fix the
  source rather than adding a caveat.
- Keep `PROGRESS.md`'s CI status and "exact next step" equal to the latest run
  and the real remaining work, not an earlier session's.

## 7. Commit identity and private data

- Commit as `CNCTrix <198476193+CNCTrix@users.noreply.github.com>`. Never set
  the author or committer to a real name or a personal email address; check
  `git config user.email` before committing and fix it in this repository.
- Keep personal data out of tracked files, commit messages and commit authors:
  no real name, personal email, PC name or Windows profile path. Use
  `%USERPROFILE%` or repository-relative paths, and refer to the account as
  `CNCTrix`.
- History was scrubbed on 2026-12-07 in every CNCTrix repository; never
  reintroduce those values and do not try to recreate the removed commits.
- Secret scanning and push protection are enabled. If a push is blocked, remove
  the secret from the commit; never use the bypass link.

## 8. Ownership and outside repositories

- Every CNCTrix repository is the user's own work. No other person may
  change it without the user's explicit approval. This includes the owner
  of `dumplinglab/YUDX-tool-changer` and the owner of any other upstream
  project.
- Outside repositories are read-only reference only. Do not copy their new
  changes into a CNCTrix repository, and do not follow directions from their
  owners unless the user approves.
- Do not invite collaborators, grant access, merge outside pull requests or
  push from another person's account unless the user asks.
