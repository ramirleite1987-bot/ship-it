---
name: groundwork
description: One-time per-project setup for the ship-it pipeline — detects tracker, repo, reviewer and notifier, asks the minimum, writes docs/agents/ config so no other skill ever asks again.
version: 1.3.0
disable-model-invocation: true
---

# Skill: groundwork

Lays the groundwork every other skill stands on: the per-project configuration (`${CLAUDE_PLUGIN_ROOT}/shared/workflow-context.md`). Runs once per project; rerunning updates the existing config instead of duplicating it. groundwork writes config as its job — the "offer to persist" write-back protocol governs the *other* skills when they resolve roles ad hoc. Respond in the conversation language (`docs/agents/language.md`; not yet configured → mirror the user's language).

**Load before acting**: `${CLAUDE_PLUGIN_ROOT}/shared/workflow-context.md` (the config this skill writes), `${CLAUDE_PLUGIN_ROOT}/shared/pr-flow.md` § Labels when platform labels apply and § Saving setup output when git exists, `${CLAUDE_PLUGIN_ROOT}/shared/github-rest.md` when a `gh` command fails, and `${CLAUDE_PLUGIN_ROOT}/shared/guardrails.md` — this skill writes project files; the loading contract applies.

## Process

### 1 — Detect (silent, no questions yet)

Run the capability detection from `${CLAUDE_PLUGIN_ROOT}/shared/workflow-context.md` for all four roles plus validation:

- **Tracker**: tracker MCPs by capability signature (never by server prefix) — list **every** one connected, two or more is an open choice for step 2; inspect remote hosts privately when git exists. Check matching CLI auth only for authorized remotes. Check for an existing `tasks/` directory.
- **Repo**: check `git rev-parse --show-toplevel`. Skip remote probes when no authorized remote exists. Prefer the configured base, then the verified remote default, then the verified local default. For fresh git record the unborn branch. If ambiguous, leave the base unresolved and flag it in the handoff.
- **Reviewer**: find who really reviews, per github-rest.md § Who reviews here: bot authors of reviews and comments on the last merged PRs. Ignore bots that only post build, deploy or coverage notes. Then derive `approval_signal` from what that bot leaves on merged PRs: `APPROVED` reviews → `approved` · only summary comments or `COMMENTED` reviews → `clean-comment` · only a check run → `checks-only`. Bot config files are a hint, not proof. All feeds and check runs read and no reviewer found → self-review, no watch. **A probe that failed is not "no bot"**: write nothing for it, ask in step 2 and mark it `unverified` in the handoff. Skip platform probes offline. Active bot → `watch: on` by default.
- **Delivery**: how the last 20 merged PRs are titled, the PR template, title-lint or commitlint config, and fixed lines the guidelines require in every PR body → propose `pr_title` / `pr_body` (placeholders in pr-flow § Pull request). **Known red checks**: checks that failed on at least 3 of the last 5 merged PRs → propose `known_red_checks`, and tell the user, since a permanently red check hides real failures.
- **Notifier**: notifier MCPs by capability signature; otherwise chat.
- **Validation**: every source in workflow-context § Validation, including CI `run:` steps and sub-folders with their own manifest outside any workspace (monorepo signals: `workspaces` field, `pnpm-workspace.yaml`, `turbo.json`; workspaces declared but empty → record root commands and note it). List each sub-project found with its commands. Those without a command that can run here (e.g. an iOS app on Linux) go to `uncovered:`. **PR size budget**: grep guideline files (`AGENTS.md`, `CLAUDE.md`, `GUIDELINES.md`, `CONTRIBUTING.md`) for a declared max-PR-size rule; **not found and unconfigured → ask in step 2** (recommended option: "500 changed production lines") — never silently omitted.
- **Labels**: for applicable remotes, retrieve all pages of labels once. Scan both `.yml` and `.yaml` under `.github/workflows/` for jobs that fail on missing labels — those labels become the `required` set in `labels.md`. Note which pipeline labels are missing.
- **Observability**: dependencies and config files (`newrelic`, `datadog`, `@sentry/*`, `prom-client`, OpenTelemetry SDKs, `winston`/`pino`); dashboards-as-code in `infra/`; guideline files. Not detected → leave for lazy resolution (create-tasks asks the first time a card needs it).
- **Guardrails (Layer 2)**: guideline files (`CLAUDE.md`, `AGENTS.md`, `GUIDELINES.md`, `CONTRIBUTING.md`) for stated conventions; generated-code markers ("do not edit" headers, codegen output dirs) → propose `protected` entries.
- **Language**: the language the user has been writing in this session — becomes the recommended answer for the conversation-language question in step 2; **never silently assumed into config**.

**Config directory** (defined at the top of workflow-context): if the project already keeps other content in `docs/agents/` (any file that is not one of ship-it's names, or one with the same name and a different purpose), propose `docs/ship-it/` instead and leave the existing files alone. If ship-it config already exists there, load it and treat this run as a review — a three-way reconcile: keep user-edited values unless they name a resource that no longer exists; show removals and additions as one diff; confirm before deleting any key. The project-index update in step 4 follows the same never-overwrite-silently rule.

### 2 — Propose and ask (one batched round; zero only when existing config already answers everything)

Present one summary of detected values. If every open choice resolved by detection or pre-existing config, **skip the ask entirely**. Otherwise, a **single** `AskUserQuestion` (up to 4 questions) covering only the genuinely open choices, detected option first marked "(Recommended)". More than 4 open → ask the ones listed first and show the rest in the summary as proposed values the user can correct. Typical open choices, in priority order:

- Tracker when several are viable (Linear *and* Notion connected, or Linear MCP *and* a GitHub remote): which platform owns the cards? Never pick one silently.
- **Reviewer when a probe failed or the bot's approval signal is unclear.**
- **Missing pipeline labels** (whenever issues or PRs will carry labels, so on any GitHub or GitLab remote): show the exact names once and offer `Create them (Recommended)` / `Map to existing labels` / `Skip` (pr-flow § Labels rule 1).
- With no tracker MCP, use the workflow-context default. Ask only if competing signals exist (for example, active local cards alongside GitHub Issues).
- Notifier target when a notifier exists (which channel / DM?).
- **PR size budget when no guideline declares one** — positive whole number: offer "500 changed production lines (Recommended)" as the anchor and accept whatever number the team wants (no upper bound). Ask only if neither configured nor detected.
- **Conversation language — always asked when not already configured**: which language should the pipeline use to talk to you? Recommended option = the language the user is writing in. Skill files are English; the conversation doesn't have to be — the answer goes to `docs/agents/language.md` so every skill in every future session opens in the right language.

### 3 — Write config

For Markdown use `scope: tasks/` unless configured. Without git omit `base_branch`. For missing validation commands omit those keys and defer discovery to the first validation run. No additional setup question is needed. Preserve existing settings on reruns.

Write the config directory in the project (`docs/agents/` unless step 1 chose another; create it if missing). Short prose header + a fenced block of values per file — human-readable, PR-reviewable. Templates:

`tracker.md`
```
platform: github-issues        # linear | jira | notion | github-issues | gitlab | markdown | ...
scope: acme/acme-api           # workspace/project/team — or the cards directory for markdown
product_docs: docs/product/
base_branch: main
language: user                 # artifact language: user (default) | en | pt-BR | ... — for teams whose cards must be readable by everyone
# Mode A (tracker MCP) only — map lifecycle states to the platform's real state names:
# states: { todo: "Backlog", in-progress: "In Progress", in-review: "In Review", done: "Done", parked: "Blocked" }
```

`labels.md` — write the **complete** role map from `${CLAUDE_PLUGIN_ROOT}/shared/pr-flow.md` § Labels (all state, category and `chaos:*` roles — omitting rows breaks the "never ask again" promise later), mapping each role to this repo's actual labels; mark missing mappings `unresolved` and resolve them before use. Never invent labels: create only the ones the user approved in step 2. Include the `required:` set detected in step 1. Pure Markdown tracker with no remote → labels have no platform to live on; write the file as an explicit `n/a (markdown mode — frontmatter labels are free-form)` instead of a map nobody consumes.

`reviewer.md`
```
reviewer: self-review          # <exact bot login, e.g. some-bot[bot]> | self-review | human-only
approval_signal: approved      # approved | clean-comment | checks-only — how this reviewer says yes (watch-pr § Notifications)
watch: off                     # on = do-task chains into /watch-pr after opening the PR
escalation: none               # team/handle to request review from when a PR ships over budget (e.g. org/tech-leads)
```

`delivery.md`
```
pr_title: "{card} | {summary}"  # or the repo's convention, e.g. "{type}({scope}): {summary} ({card})"
pr_body: []                     # fixed lines every PR body must carry, on top of the repo's PR template
workers: single                 # single (default) | fleet — several agents at once need a shared tracker and a real notifier
known_red_checks: []            # checks already failing before our changes: reported, never "fixed" by us
```

`notifier.md`
```
channel: chat                  # chat | slack | discord | teams | email
target: none                   # channel/DM id when not chat — personal ids go to user memory, never here
```

`language.md`
```
conversation: pt-BR            # language every skill uses to talk to the invoking user — asked by groundwork, never silently assumed. Artifact language (cards/PR comments) lives in tracker.md
```

`validation.md`
```
lint: npm run lint
typecheck: npm run typecheck
test: npm run test
# one line per sub-project with its own commands, e.g.
# server/: { lint: npm run lint, test: npm test }
uncovered: []                  # sub-projects with no command that runs here, e.g. [ios/]
pr_size_budget: 500            # max changed production lines per PR (tests/fixtures/generated excluded)
guidelines: AGENTS.md          # files every implementation must read first (groundwork step 4 guarantees it exists)
```

`observability.md` (preserve optional `health` policies for `/watch-health`. Write when detected; otherwise create-tasks resolves it lazily — full chain in workflow-context § Observability)
```
platform: none                 # newrelic | datadog | grafana | sentry | cloudwatch | otel | none
logger: console                # detected logger — or pino (Node default suggestion) — or console if the user declined
conventions: none              # event naming, dashboards-as-code location, alert policy dir
```

`guardrails.md` (optional — write only when the project has rules beyond the universal invariants in `${CLAUDE_PLUGIN_ROOT}/shared/guardrails.md`)
```
protected: []                  # extra paths skills must never edit (generated code, vendored dirs)
forbidden: []                  # extra operations beyond the universal invariants
notes: none
```

Personal facts the user gave you (their Slack member ID, DM preferences) go to **user memory**, never into the repo.

### 4 — Wire it into every session (every agent)

Write one `## ship-it pipeline` section into the project's **`AGENTS.md`** (create the file if missing) and follow the table in workflow-context § Project index for CLAUDE.md: never create it, and when the table calls for the `@AGENTS.md` line (a plain link or mention is not an import) propose it in the step 5 question.

```markdown
## ship-it pipeline

This project is configured for the ship-it pipeline.
Config directory: <chosen directory>/ (<the files written>).
Skills must read it instead of asking. Learned project rules are written back there.
Conversation language: <value of language.md> (source of truth: language.md in the config directory).
```

This is what makes the config load in every future session. The language line is a deliberate exception to "index only, no values inline": it lets the first reply already come out in the right language. On reruns regenerate it from `language.md`.

**Migrating from 1.2 or earlier**: a section headed `## Agent skills` whose text says `This project is configured for the ship-it pipeline` is ours. Show the diff and replace it with the section above in AGENTS.md. In CLAUDE.md, swap our copy for the `@AGENTS.md` line in one edit, only after the step 5 yes. Declined → leave CLAUDE.md exactly as it is. Say in the handoff that it still holds the old section, that nobody will update it, and that Claude Code will not see the new one in AGENTS.md. An `## Agent skills` section without that sentence belongs to another tool: do not touch it.

### 5 — Save and hand off

Ask once, in one round, everything still pending: how to save the files (pr-flow § Saving setup output) and the `@AGENTS.md` line when step 4 needs it. Then report: each role → resolved value → source (config — pre-existing / detected / asked / default), files written, and the pipeline order (`/create-product` → `/create-tasks` → `/do-task` → `/chaos-engineering`). If the notifier resolved to `chat`, add the fleet warning: unattended/automode runs that park will notify nobody — configure a real notifier before running fleets (autonomy.md). If the user wanted a platform whose MCP isn't connected, give the registration instructions for their environment and suggest a restart if capability refresh fails — config already written survives the restart.

## Guardrails (this skill, on top of shared/guardrails.md)

- Never create projects or channels on any platform, and labels only after the explicit yes in step 2 — otherwise groundwork maps what exists.
- Never store tokens/secrets in `docs/agents/` — connection auth belongs to MCP/CLI config.
- `AGENTS.md` edits are append/update of the `## ship-it pipeline` section only. `CLAUDE.md` gets at most the one import line (replacing our own old section when migrating), after a yes. Never rewrite the rest of either.
