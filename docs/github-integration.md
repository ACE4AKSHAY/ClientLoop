# GitHub

A server operator binds GITHUB_REPOSITORY (owner/repo) to GITHUB_ORGANIZATION_ID. Use a fine-grained backend token with repository metadata, collaborator read and issue write permissions. For local development only, GITHUB_USE_CLI=true uses the signed-in GitHub CLI without reading out its credentials. No user-supplied URLs or tokens go to the browser.

Connect inspects the destination, collaborators and labels. Approval requires an admin, an explicit flag and an extra review for uncertain drafts. Assignment is optional and checked against the configured collaborator list. The actual assignees come from GitHub. Review names and text before approving public issues.

Reserve the ticket under a database lock and commit before a single POST. Never automatically retry a POST. A CLI launch failure, a [rate limit rejection](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) or a definite validation refusal releases the draft for a new review. A timeout or lost response keeps the reservation. See the recovery steps below. A closed GitHub issue has no technical verification authority.

For approval, fetch the ticket detail immediately before review. Return the opaque preview value in the approval payload along with approved and reviewed. The preview and approval separately read GitHub. A changed title, body, attempt, repository ID, name or visibility triggers 409. The final check and GitHub publication are separate operations. Keep the repository visibility stable during publication. Reload and review the new text. The optional assignee field takes a connected collaborator username. This is independent of the suggested engineer. The older assign flag chooses the mapped suggestion. Do not send both.

## If a submission is interrupted

1. Choose **Sync GitHub**. A linked issue is checked against its GitHub ID. For a new submission the API records the [authenticated GitHub user](https://docs.github.com/en/rest/users/users#get-the-authenticated-user), attempt UUID and start time. Sync looks for one matching [issue](https://docs.github.com/en/rest/issues/issues#list-repository-issues) with the expected author, title, body and attempt marker. It skips pull requests and stops at 500 records or one minute before the attempt.
2. If no match is found, inspect open and closed issues on GitHub. Check for edits or a removed marker. Never release a reservation if the issue exists. Ambiguous matches and incomplete searches require operator review. Legacy reservations without an attempt ID require manual investigation.
3. When sure no issue exists, wait five minutes from the attempt and use **Recover an interrupted publication**. Confirm the manual check. The API locks the ticket, checks the same attempt and searches again. A clear result creates an audit entry and returns the ticket to review. A separate fresh approval is required to publish.

Use a user-owned token or the signed-in CLI so GitHub can identify the publishing account. The sign-in OAuth app is separate.
