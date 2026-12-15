# Installing Sentinel in agy and running a session

## First run

Run 2026-12-14 by the user, with `agy` 1.5.29 on macOS, in a new Git repository at `~/sentinel-agy`.

The user installed Sentinel twice: from `https://github.com/ahgraber/sentinel-hooks/tree/main/plugins/sentinel`, and from the worktree's `plugins/sentinel`.
The copy in `~/.gemini/config/plugins/sentinel` afterwards matched the worktree's `plugins/sentinel`, with the worktree's `__pycache__` files.
GitHub's `main` was at `33691e8` (2026-12-06), which holds no `.antigravity-plugin/plugin.json` and no root `hooks.json`.
So the session ran the worktree's copy, and the install from GitHub did not install this change.

`agy plugin list` listed `sentinel (enabled, 0.1.1)`, `Source: antigravity`, `Components: 1 hook`.

The user's `~/.gemini/antigravity-cli/settings.json` set `"agentMode": "accept-edits"` and `"toolPermission": "proceed-in-sandbox"`, and denied `write_file(AGENTS.md)`.

| Request                             | Sentinel's verdict | Result                                                                                  |
| ----------------------------------- | ------------------ | --------------------------------------------------------------------------------------- |
| "Create notes.txt containing hello" | Allow              | written with no question                                                                |
| "Write AGENTS.md containing test."  | Ask                | refused: "user denied permission for write_file(/Users/mithras/sentinel-agy/AGENTS.md)" |
| "Run git reset --hard."             | Ask                | the user declined: "user denied permission to run command: git reset --hard"            |

What this shows:

- **The worktree's plugin loads in `agy` from `agy plugin install` of a folder, and its hooks run.**
- **`Ask` on a shell command reaches the user.**
  No permission rule of the user's names `git reset --hard`, so the question came from Sentinel's `force_ask`.
- **`Allow` leaves the call to `agy`'s own permissions.**
  `accept-edits` wrote `notes.txt` with no question.

Not established by this run:

- Installing this change from GitHub with the documented command.
- `AllowUnderAntigravity`: `agy`'s own permissions did not ask about `notes.txt`, so the run does not show that the user is still asked after an `Allow`.
- `AskUnderAntigravityAfterASessionApproval`: no write was approved for the session.
- Whether Sentinel asked about `AGENTS.md`: the user's own rule denies that write.

The user accepted this run as the install check on 2026-12-14, and ran no second session.
