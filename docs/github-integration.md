# GitHub

A server operator binds GITHUB_REPOSITORY (owner/repo) to GITHUB_ORGANIZATION_ID. Use a fine-grained backend token with repository metadata, collaborator read and issue write permissions. For local development only, GITHUB_USE_CLI=true uses the signed-in GitHub CLI without reading out its credentials. No user-supplied URLs or tokens go to the browser.

Connect inspects the destination, collaborators and labels. Approval requires an admin, an explicit flag and an extra review for uncertain drafts. Assignment is optional and checked against the configured collaborator list. The actual assignees come from GitHub. Review names and text before approving public issues.

Reserve the ticket under a database lock and commit before a single POST. Never automatically retry a POST. Sync uses the stored number or searches up to 500 recent issues for a unique HTML marker after an uncertain outcome. If a rejected request never reached GitHub, inspect the repository manually before an operator restores a draft. A closed GitHub issue has no technical verification authority.
