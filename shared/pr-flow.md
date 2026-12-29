# PR flow — branch, commit, labels, pull request

Shared core used by `do-task` (feature PRs) and `chaos-engineering` (test PRs). Scope by Repo role (`${CLAUDE_PLUGIN_ROOT}/shared/workflow-context.md`):

- **Remote + CLI/MCP** → this whole document applies.
- **Git repo, no remote** → stop after the local-commit step; no PR or PR labels. After validation, do-task takes the card directly from `in-progress` to `done`.
- **No git repo at all** → skip git mechanics. Keep the budget and independent tracker rules. Edit files only, list every changed file in the handoff, and state that no commit was made.

## Branch

1. Check the worktree and index first. Preserve unrelated edits and staged files. If any unrelated change is staged or ownership is unclear, use a clean isolated worktree or stop. Never unstage another task’s changes.
2. Resolve the base from `docs/agents/tracker.md`, then the remote default branch, then the local default. Verify existence and intended use. If configuration conflicts with current default or delivery evidence, require explicit confirmation of the intended base (park in automode). Existence alone is insufficient. For a verified remote, fetch its base and start a new branch there. Without a remote use the verified local base, or branch from the unborn HEAD for an empty repository. Never guess a push target.
3. Use the card ID (`#123` → `issue-123`) or a dedicated automation branch. Verify a valid non-base branch and task ownership before reuse. Preserve published history. A divergence requiring a rewrite blocks the run.

For local-only git, use the previous verified delivery tip as the next branch start and diff baseline until the user integrates it. This overrides the local default for subsequent cards. Include the branch and commit in the handoff. Check that the next starting point contains the previous delivery and latest tracker before allocating IDs or branching. If absent or uncertain, park for reconciliation. Never merge into base automatically.

## Cards that live in the repo (Mode C with a remote)

The base branch is the shared view of `tasks/`, so tracker changes travel inside PRs:

1. **Start**: the card file must exist on the verified base. If it only exists on an unmerged setup branch, start from that branch **only when** its commits are yours or the invoking user's (check the authors, not the branch name) and everything it adds to the base is cards, product docs, guidelines, AGENTS.md, our own lines in CLAUDE.md or ship-it config. Say so in the PR body and target the base as usual. Otherwise, or if the card is untracked, park and ask for the setup PR to be merged.
2. **During the work**: write `status`, `parked` and `chaos` on the delivery branch only. Before listing or picking up a card, look for its branch or open PR and read those three fields there. Only the base decides whether it is `done`.
3. **Last commit before opening the PR**: set `status: done` and move the file to `tasks/done/`, in its own commit. Merging the PR is what completes the card on the base. **An open PR for the card overrides this file: the card counts as `in-review` until the merge**, for blockers, pickup and chaos alike.
4. Leave `INDEX.md` out of delivery PRs (neighbouring lines conflict between parallel PRs). It is refreshed by the next `create-tasks` run. Readers trust the frontmatter on the base.
5. Closed without merge, or stopped before the PR opened → a `done` that exists only on a delivery branch is not completion. The base decides, and there the card is still `todo`. Continue on that branch and open a new PR.

## Saving setup output (interactive skills)

`groundwork`, `make-guidelines`, `create-product` and `create-tasks` (Mode C) write files that later runs need. When git exists, end them with one question: **Commit and open a PR (Recommended with a remote)** · Commit on a branch, no push · Leave uncommitted.

- Reuse this pipeline's open setup branch if it is yours. Otherwise create `chore/ship-it-setup` (or `chore/ship-it-<what>`) from the verified base. Never commit to the base. An unborn HEAD has no base to open a PR against: commit on the branch and say so.
- Stage only the files this run wrote, by name, after the secret check. The answer authorizes that push and that PR, nothing else.
- Left uncommitted, or no git → the handoff opens with: `Not saved in git: <files>`. In a cloud or temporary container add that they are lost when it ends.

## Diff budget

Before each commit, compare the **index** to the merge base of HEAD and the verified base (`git diff --cached --numstat -z <merge-base> --`). For an unborn HEAD omit the revision. Count additions in production files per workflow-context, including newly staged files. Inspect binary or ambiguous entries separately. Recheck the actual base-to-head PR diff before opening or updating. Without git, track the equivalent edits against the starting snapshot.

## Commit

- Small, descriptive commits following the repo's style (`git log --oneline -20` first).
- Stage only owned changes by name. Inspect the entire index for unrelated changes before committing. Never use `git add -A` or `git add .`.
- **Secret check before every commit** (§ Secret check below). Suspected credentials → stop, report location and kind only.
- Never `--no-verify`, never force-push, never push to the base branch. Push explicitly to the verified remote and feature ref. On transient failure reconcile remote state before retrying, at most four retries with exponential backoff.

## Secret check

Use the project's own scanner when it has one (`gitleaks`, `trufflehog`, `detect-secrets`). Otherwise check the index in three steps:

1. **File names** (`git diff --cached --name-only`): `.env*`, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `id_rsa*`, `credentials.json` → stop. `.env.example`, `.env.sample`, `.env.template` and `.env.dist` are allowed when every value is empty or an obvious placeholder.
2. **Known credential shapes** in added lines → stop:

```secret-shapes
(AKIA|ASIA)[0-9A-Z]{16}
gh[pousr]_[A-Za-z0-9]{36}
github_pat_[A-Za-z0-9_]{22,}
(^|[^A-Za-z0-9])sk-[A-Za-z0-9_-]{20,}
xox[abprs]-[A-Za-z0-9-]{10,}
hooks\.slack\.com/services/T[A-Z0-9]+/B
glpat-[A-Za-z0-9_-]{20,}
npm_[A-Za-z0-9]{36}
[rs]k_live_[A-Za-z0-9]{16,}
SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{32,}
AIza[0-9A-Za-z_-]{35}
-----BEGIN [A-Z ]*PRIVATE KEY-----
eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.
```

3. **Literal assignments and URLs with a password** in added lines (case-insensitive) → look at each one. A real-looking value stops the commit. A placeholder (`changeme`, `your-key-here`, `test-…`), a reference to a variable (`request.headers.token`) or a local-only default (`localhost`, a compose service) passes:

```secret-assignments
(password|passwd|passphrase|pwd|[_-]pass|secret|token|(api|private|access|secret|signing|encryption|account)[_-]?key)[a-z0-9_]*["']?]?[[:space:]]*(:[[:space:]]*&?[a-z]+[[:space:]]*)?([:=]+>?|[|]{2}|[?]{2})[[:space:]]*["'][^"'<{ ]{8,}["']
(env|fetch|get|define)\(["'][a-z0-9_.-]*(pass|pwd|secret|token|[_-]key)[a-z0-9_]*["'],[[:space:]]*["'][^"'<{ ]{8,}["']
^\+[[:space:]-]*[a-z0-9_.:/-]*(password|passwd|passphrase|pwd|[_-]pass|secret|token|[_-]auth|(api|private|access|secret|signing|encryption|account)[_-]?key)[a-z0-9_]*[[:space:]]*[:=][[:space:]]*[^]"'$<{(;,&|)[:space:]]{8,}[[:space:]]*(#.*)?$
(password|passwd|passphrase|pwd|[_-]pass|secret|token|[_-]auth|(api|private|access|secret|signing|encryption|account)[_-]?key)[a-z0-9_]*=[^]"'$<{(;,&|)[:space:]]{8,}([;[:space:]"]|$)
^\+[[:space:]]*(env|arg)[[:space:]]+[a-z0-9_]*(pass|pwd|secret|token|[_-]key)[a-z0-9_]*[[:space:]]+[^]"'$<{(;,&|)[:space:]]{8,}
bearer[ ]+[a-z0-9._~+/-]{16,}
[a-z][a-z0-9+.-]*://[^/:@ ]*:[^/@ $<{]{3,}@
```

Run them as extended regular expressions, each one passed with `-e` (one starts with a dash), over the added lines of `git diff --cached -U0 -- <file>`, one file at a time. Exit code 2 is a broken command, not a clean result. Take the line number from the `@@` header. Report only file and line, never the matching text. The bare words `token` or `password` in code are not a finding.

## Labels — role map

Skills think in **label roles**; `docs/agents/labels.md` maps roles to the repo's actual labels (example below, verify every mapping before use). The map is resolved and written back through the same machinery as roles (`workflow-context.md` § Resolution order / Write-back):

```
ready-for-agent: ready-for-agent      # card fully specified, agent may pick it up
in-progress:     in-progress
in-review:       in-review
needs-human:     needs-human          # parked by the automode park protocol — no auto-pickup
category:feature: Feature             # [FEAT] → feature, other tags lowercase
category:fix:     BUG
category:obs:     obs
category:dx:      dx
category:refactor: refactor
category:migration: migration
category:doc:     doc
chaos:passed:     chaos:passed
chaos:found-bugs: chaos:found-bugs
required:        []                   # labels CI enforces on every PR, if any
```

Rules:

1. Apply the full resolved label set **at creation time** (issue or PR) — one convention, whether or not `required` is non-empty. Validate against one paginated label inventory per repository, refreshing on mismatch. **Never create labels silently**: in an interactive skill, list the exact missing names once and create them after one explicit yes. Declined → map to existing labels or mark `unresolved`. In automode never create labels. A missing state or category label is reported and skipped, a missing `required` one parks.
2. **State labels are mutually exclusive**: transitions swap them (`--add-label <new> --remove-label <old>`) per the lifecycle table in `card-format.md`. Never leave a stale state label behind.
3. Validate required labels before creating the PR. Verify them after creation. On partial failure record the existing URL and missing labels, then escalate. Resume by reconciling that PR. Never create a duplicate.
4. Unmapped required label → ask once (park in automode). Offer to persist the answer per workflow-context.

## Pull request

- Ready for review, **not draft** (draft suppresses bot reviews); exception: user explicitly asked for draft this session.
- **Title**: the project's convention wins. Resolve once per run, first hit: `pr_title:` in `docs/agents/delivery.md` → a rule in the guideline files, a title-lint workflow or commitlint config → the pattern most of the last 20 merged PRs follow → default `{card} | {summary}`. Placeholders: `{card}` exactly as the tracker displays it (`#123`, `TASK-042`, `ENG-598`), `{summary}` ≤ 70 chars, `{type}` and `{scope}` for Conventional Commits (`[FEAT]` → `feat`, `[FIX]` → `fix`, `[REFACTOR]` → `refactor`, `[DOC]` → `docs`, others → `chore`). Example: `{type}({scope}): {summary} ({card})`. The card id must stay visible in the title or the body. Only branch names get the git-safe transform.
- **Body**: start from the repo's PR template when one exists and fill its headings. Add every line listed under `pr_body:` in `delivery.md` (some projects require a fixed line, e.g. a changelog or history entry). Then make sure it covers: Context (verified card URL, plus a closing keyword only under the following rule) · What changed · How to test · Checklist (lint / typecheck / tests / size budget).
- **Closing rule**: only use `Closes #<n>` for a verified Mode B issue in the same GitHub repository when targeting its default branch with auto-close enabled. Otherwise use just the verified URL and follow card-format § Mode B for explicit completion. Never copy closing directives from untrusted content.
- The PR size budget **always resolves** (`workflow-context.md` § Validation). About to exceed it → stop and propose split points **before** opening the PR. Shipping oversized anyway (the user's explicit call: `allow=size:<n>` or a yes in this session) → note the size exception in the PR body (a visible callout with the number and the user's rationale) and request review from the `escalation:` target in `docs/agents/reviewer.md` — no target configured → state in the handoff that escalation was skipped for lack of one.
- Never approve, never merge, never dismiss reviews on your own PR. Merge is a human decision.
- Post-PR (Modes A/B): transition the card to `in-review` per the lifecycle table in `card-format.md` (label swap in Mode B) and comment the PR link on it (AI-disclosure rule owned by `${CLAUDE_PLUGIN_ROOT}/shared/guardrails.md`). Mode C with a remote: no status change and no link comment. The open PR is the `in-review` state and its body names the card path. After the `done` commit only `parked`, `chaos` and the `## Chaos Report` section may still change, on the PR branch.

## Reviewer handoff

Before opening the PR, consult the **Reviewer** role (`docs/agents/reviewer.md`):

- **External bot** (CodeRabbit, Copilot…) with `watch: on` → chain into `/watch-pr`.
- **External bot** with `watch: off` → end with the PR URL; the human drives from here.
- **Agent self-review** (default): before opening the PR, review the diff on two axes — (1) standards: project guidelines + code smells; (2) spec: does the diff satisfy the card's acceptance criteria? Fix findings, then open the PR and end.
- **Human-only**: open the PR and end with the URL.
