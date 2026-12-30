# Changelog

## 1.3.0

Changes in this fork over [samsantosb/ship-it](https://github.com/samsantosb/ship-it) 1.2.0. They come from trying the pipeline against real repositories.

### Upgrading from 1.2

- Run `/groundwork` again. It loads the existing config, keeps your values, shows the differences and asks before deleting any key. Nothing is committed without a yes.
- The project section is now `## ship-it pipeline` in AGENTS.md only. groundwork replaces the old `## Agent skills` copies it wrote.
- New optional config: `delivery.md` (`pr_title`, `pr_body`, `workers`, `known_red_checks`), `approval_signal` in `reviewer.md`, `uncovered` in `validation.md`, `parked` in `states:`. All are optional, but three defaults changed: without `pr_title` the repository's own convention is used (set `"{card} | {summary}"` for the 1.2 title), without `workers` one agent at a time is assumed, and the approval notice now also waits for failed non-required checks unless they were already red.
- **Running several agents at once? Set `workers: fleet` in `delivery.md` before upgrading.** The single-worker lock is local, and other machines cannot see it.

### Setup

- **AGENTS.md is no longer hidden by CLAUDE.md.** One copy of the section, in AGENTS.md. CLAUDE.md is never created, and an existing one only gains an `@AGENTS.md` line after a yes.
- **Works where `gh pr` is refused.** `shared/github-rest.md` has REST equivalents. A failed probe is recorded as unknown, never as "no reviewer" or "no labels".
- **Finds the real reviewer** from the bots that reviewed recent PRs, including GitHub Apps.
- **Follows the project's PR title and body convention** instead of always using `<card> | <summary>`.
- **Offers to commit what setup writes**, and says clearly when it was not saved.
- **Creates missing labels after one explicit yes.** Never silently, never unattended.
- **Finds more validation commands**: CI steps, README, `pyproject.toml`, Swift packages and sub-folders outside workspaces. Sub-projects it cannot validate are named.
- **Leaves an existing `docs/agents/` alone** and uses another directory when that one is taken.
- **Asks which tracker to use** when more than one is connected.

### Execution

- **Merged cards get completed.** `/do-task <card>` first completes that card and its blockers when their PR was already merged. With no argument it lists every such card and changes nothing.
- **Exceptions by argument**: `allow=<path>`, `allow=dep:<name>@<version>`, `allow=size:<n>`. Only what the user types counts, never text in a card.
- **Local Markdown cards work with a remote**: status changes travel in the task's own PR, and merging it completes the card.
- **Single-worker mode is the default**, with a local lock and checkpoint and no dispatcher.
- **Secret check looks for credential values** (known formats, assignments, URLs, bearer headers), not for the bare words `token` or `password`.

### Review and chaos

- **Reviewers that never formally approve are supported** through `approval_signal`, and "review not done" notices are reported.
- **Checks that were already red are separated** from failures caused by the PR.
- **Chaos findings on an open PR stay visible** when no required check can block the merge.

### Maintenance

- `evals/check.py` verifies safety rules, section references and config keys. Unit tests prove that it fails when one of them is removed. Both run on every pull request.
