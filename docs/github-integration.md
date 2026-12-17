# GitHub

A server operator binds GITHUB_REPOSITORY (owner/repo) to GITHUB_ORGANIZATION_ID. Use a fine-grained backend token with repository metadata, collaborator read and issue write permissions. For local development only, GITHUB_USE_CLI=true uses the signed-in GitHub CLI without reading out its credentials. No user-supplied URLs or tokens go to the browser.

Connect inspects the destination, collaborators and labels. Approval requires an admin, an explicit flag and an extra review for uncertain drafts. Assignment is optional and checked against the configured collaborator list. The actual assignees come from GitHub. Review names and text before approving public issues.

Reserve the ticket under a database lock and commit before a single POST. Never automatically retry a POST. Sync uses the stored number or searches up to 500 recent issues for a unique HTML marker after an uncertain outcome. A CLI launch failure restores the original draft for review. A timeout or lost response leaves an uncertain submission. Use Sync GitHub and inspect the repository before any manual recovery. A closed GitHub issue has no technical verification authority.

For approval, fetch the ticket detail immediately before review. Return the opaque preview value in the approval payload along with approved and reviewed. A changed title, body or destination triggers 409. Reload and review the new text. The optional assignee field takes a connected collaborator username. This is independent of the suggested engineer. The older assign flag chooses the mapped suggestion. Do not send both.
