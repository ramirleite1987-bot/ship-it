# GitHub over REST — when `gh pr`, `gh issue` or `gh auth status` fail

Shared core. Load it when a remote is on GitHub and a `gh` command fails or is refused. Many hosted agents (Claude Code cloud sessions, CI tokens, proxies) block GraphQL, and `gh pr` / `gh issue` / `gh auth status` depend on it, while `gh api` still works. Prefer the porcelain command where it works. The contracts name porcelain commands. These are their equivalents.

## A failed probe is not an answer

| Result | Meaning | Do |
|---|---|---|
| Success with rows | found | use it |
| Success, zero rows, all pages read | really absent | record as absent |
| 401, 403, "not permitted", proxy refusal, timeout | **unknown** | try the REST route below, then mark the value `unverified` and ask (park in automode if required) |
| 404 | absent **or** no permission to see it | confirm with `gh api repos/O/R`. Still unsure → `unverified` |

Never write "no reviewer", "no labels" or "no required checks" to config from a failed probe.

## Recipes

Replace `O/R` with the verified owner/repo, `N` with the number, `SHA` with the head commit. Add `per_page=100&page=1`, `page=2`… until a page returns fewer than 100 rows (`--paginate` may stop early behind a proxy). Write long text to a file outside the checkout and send it with `-F body=@<file>`.

**Access**
- Identity: `gh api user --jq .login` (an app or CI token may get 403 here. Continue with the next line)
- Repo, permissions, Issues enabled, default branch: `gh api repos/O/R --jq '{default_branch,has_issues,permissions}'`

**Pull requests**
- By branch: `gh api 'repos/O/R/pulls?state=all&head=O:BRANCH' --jq '.[]|[.number,.state,.merged_at]'`
- Read: `gh api repos/O/R/pulls/N` — `merged`, `mergeable`, `mergeable_state` (`dirty` = conflict · `blocked` = review or required check missing · `unstable` = a non-required check failed · `clean`). `null` or `unknown` = still computing, read again.
- Create: `gh api repos/O/R/pulls -f title='…' -f head=BRANCH -f base=BASE -F body=@file -F draft=false`
- Edit body or title: `gh api -X PATCH repos/O/R/pulls/N -F body=@file`
- Request review: `gh api repos/O/R/pulls/N/requested_reviewers -f 'reviewers[]=LOGIN'` (teams: `team_reviewers[]`)

**Reviews and comments** — read all three feeds, they do not overlap
- Reviews: `repos/O/R/pulls/N/reviews` (`state`, `commit_id`, `user.login`, `user.type`)
- Inline comments: `repos/O/R/pulls/N/comments`. Reply: `gh api repos/O/R/pulls/N/comments/ID/replies -F body=@file`
- Conversation: `repos/O/R/issues/N/comments`. Post: `gh api repos/O/R/issues/N/comments -F body=@file`
- REST has no `reviewDecision`. Take each reviewer's latest review that is `APPROVED`, `CHANGES_REQUESTED` or `DISMISSED` and keep only approvals whose `commit_id` is the current head.
- Resolved threads are not in REST. Try `gh api graphql`. In Claude Code cloud use `gh api repos/O/R/pulls/N/ccr/review_threads`. If neither works, treat threads you have not answered as open and say so.

**Checks**
- `repos/O/R/commits/SHA/check-runs` **and** `repos/O/R/commits/SHA/status` (older integrations only appear in the second)
- Required checks: `repos/O/R/rules/branches/BASE` and `repos/O/R/branches/BASE/protection/required_status_checks`. A 403 or 404 on the second without admin rights means unknown, not none.
- Job log: `gh api repos/O/R/actions/jobs/JOB_ID/logs`
- Retry failed jobs once: read `run_attempt` at `repos/O/R/actions/runs/RUN_ID`, then `gh api -X POST repos/O/R/actions/runs/RUN_ID/rerun-failed-jobs`

**Issues and labels** (the issues feed also returns pull requests: drop rows that have `pull_request`)
- List by label: `gh api 'repos/O/R/issues?state=open&labels=ready-for-agent' --jq '.[]|select(.pull_request|not)|[.number,.title]'`
- Create: `gh api repos/O/R/issues -f title='…' -F body=@file -f 'labels[]=ready-for-agent' -f 'labels[]=Feature'`
- Swap state label: `gh api repos/O/R/issues/N/labels -f 'labels[]=in-review'`, then `gh api -X DELETE repos/O/R/issues/N/labels/in-progress` (URL-encode the name)
- Complete: `gh api -X PATCH repos/O/R/issues/N -f state=closed -f state_reason=completed`
- Sub-issue: `gh api repos/O/R/issues/PARENT/sub_issues -F sub_issue_id=<child .id, not its number>`
- Labels: list `repos/O/R/labels`. Create, only under pr-flow § Labels rule 1: `gh api repos/O/R/labels -f name='…' -f color=ededed`

**Who reviews here** — bots, counted over the last 20 merged PRs
1. `gh api 'repos/O/R/pulls?state=closed&sort=updated&direction=desc&per_page=30' --jq '[.[]|select(.merged_at)][0:20][].number'`
2. For each number read the reviews and conversation feeds and keep authors with `user.type == "Bot"`.
3. In `gh pr list --search`, a GitHub App needs the `app/` prefix: `reviewed-by:app/coderabbitai`. The bare login returns zero rows even when the bot reviews every PR.

Re-read every write before reporting it as done. After a timeout on a write, look for the result first and never create a duplicate.
