# GitHub over REST — when `gh pr`, `gh issue` or `gh auth status` fail

Shared core. Load it when a remote is on GitHub and a `gh` command fails or is refused. Many hosted agents (Claude Code cloud sessions, CI tokens, proxies) block GraphQL, and `gh pr` / `gh issue` / `gh auth status` depend on it, while `gh api` still works. Prefer the porcelain command where it works. The contracts name porcelain commands. These are their equivalents.

This is for technical failures only. If the user or the harness's permission rules denied the command, that is a decision: do not repeat it by another route. Ask, or park.

## A failed probe is not an answer

| Result | Meaning | Do |
|---|---|---|
| Success with rows | found | use it |
| Success, zero rows, all pages read | really absent | record as absent |
| 401, 403, "not permitted", proxy refusal, timeout | **unknown** | try the REST route below, then mark the value `unverified` and ask (park in automode if required) |
| 404 | absent **or** no permission to see it | confirm with `gh api repos/O/R`. Still unsure → `unverified` |

Never write "no reviewer", "no labels" or "no required checks" to config from a failed probe.

## Recipes

Replace `O/R` with the verified owner/repo, `N` with the number, `SHA` with the head commit. Add `per_page=100&page=1`, `page=2`… until a page returns fewer than 100 rows (`--paginate` may stop early behind a proxy). Write titles and bodies to a file outside the checkout and send them with `-F title=@<file>` / `-F body=@<file>` (title file without a final newline): card text never goes inside the command itself.

**Access**
- Identity: `gh api user --jq .login` (an app or CI token may get 403 here. Continue with the next line)
- Repo, permissions, Issues enabled, default branch: `gh api repos/O/R --jq '{default_branch,has_issues,permissions}'`

**Pull requests**
- By branch: `gh api 'repos/O/R/pulls?state=all&head=O:BRANCH' --jq '.[]|[.number,.state,.merged_at]'`
- Read: `gh api repos/O/R/pulls/N` — `merged`, `mergeable`, `mergeable_state` (`dirty` = conflict · `blocked` = review or required check missing · `unstable` = a non-required check failed · `clean`). `null` or `unknown` = still computing, read again.
- Create: `gh api repos/O/R/pulls -F title=@title -f head=BRANCH -f base=BASE -F body=@file -F draft=false`. It takes no labels: add them next with the labels route
- Edit body or title: `gh api -X PATCH repos/O/R/pulls/N -F body=@file`
- Request review: `gh api repos/O/R/pulls/N/requested_reviewers -f 'reviewers[]=LOGIN'` (teams: `team_reviewers[]`)

**Reviews and comments** — read all three feeds, they do not overlap
- Reviews: `repos/O/R/pulls/N/reviews` (`state`, `commit_id`, `user.login`, `user.type`)
- Inline comments: `repos/O/R/pulls/N/comments`. Reply: `gh api repos/O/R/pulls/N/comments/ID/replies -F body=@file`
- Conversation: `repos/O/R/issues/N/comments`. Post: `gh api repos/O/R/issues/N/comments -F body=@file`
- REST has no `reviewDecision`. Take each reviewer's latest review that is `APPROVED`, `CHANGES_REQUESTED` or `DISMISSED` and compare. Any reviewer whose latest is `CHANGES_REQUESTED` → not approved. Otherwise approved needs at least one `APPROVED` with `commit_id` equal to the current head and a `mergeable_state` other than `blocked`. Still `blocked` → report "approved by X, merge still blocked", not Approved.
- Resolved threads are not in REST. Try `gh api graphql`. In Claude Code cloud use `gh api repos/O/R/pulls/N/ccr/review_threads`. If neither works, treat threads you have not answered as open and say so.

**Checks**
- `repos/O/R/commits/SHA/check-runs` **and** `repos/O/R/commits/SHA/status` (older integrations only appear in the second). In `/status` read `statuses[]`, not `state`: with zero statuses GitHub still answers `pending`
- Required checks: `repos/O/R/rules/branches/BASE` and `repos/O/R/branches/BASE/protection/required_status_checks`. A 403 or 404 on the second without admin rights means unknown, not none.
- Job log: `gh api repos/O/R/actions/jobs/JOB_ID/logs`
- Retry failed jobs once: read `run_attempt` at `repos/O/R/actions/runs/RUN_ID`, then `gh api -X POST repos/O/R/actions/runs/RUN_ID/rerun-failed-jobs`

**Issues and labels** (the issues feed also returns pull requests: drop rows that have `pull_request`)
- List by label: `gh api 'repos/O/R/issues?state=open&labels=ready-for-agent' --jq '.[]|select(.pull_request|not)|[.number,.title]'`
- Create: `gh api repos/O/R/issues -F title=@title -F body=@file -f 'labels[]=ready-for-agent' -f 'labels[]=Feature'`
- Swap state label: `gh api repos/O/R/issues/N/labels -f 'labels[]=in-review'`, then `gh api -X DELETE repos/O/R/issues/N/labels/in-progress` (URL-encode the name). REST creates an unknown label instead of failing, so check the exact name in `repos/O/R/labels` first
- Complete: `gh api -X PATCH repos/O/R/issues/N -f state=closed -f state_reason=completed`
- Sub-issue: `gh api repos/O/R/issues/PARENT/sub_issues -F sub_issue_id=<child .id, not its number>`
- Labels: list `repos/O/R/labels`. Create, only under pr-flow § Labels rule 1: `gh api repos/O/R/labels -f name='…' -f color=ededed`

**Who reviews here** — bots, counted over the last 20 merged PRs
1. `gh api 'repos/O/R/pulls?state=closed&sort=updated&direction=desc&per_page=100' --jq '[.[]|select(.merged_at)][0:20][].number'`. Fewer than 20 → read the next page. No merged PR at all → unknown, not "no bot".
2. For each number read the reviews and conversation feeds and keep authors with `user.type == "Bot"`. Also read `check-runs` on each head: a check created by a review app of its own is a `checks-only` candidate, recorded by that app's login. Confirm it with the user. A review job that runs inside GitHub Actions (`app.slug` = `github-actions`) is never `checks-only`, because every other job has the same slug: use the login that posts its comments, or treat it as a normal check.
3. In `gh pr list --search`, a GitHub App needs the `app/` prefix: `reviewed-by:app/coderabbitai`. The bare login returns zero rows even when the bot reviews every PR.

Re-read every write before reporting it as done. After a timeout on a write, look for the result first and never create a duplicate.
