# GitHub

A server operator binds GITHUB_REPOSITORY (owner/repo) to GITHUB_ORGANIZATION_ID. Use a fine-grained backend token with repository metadata, collaborator read and issue write permissions. For local development only, GITHUB_USE_CLI=true uses the signed-in GitHub CLI without reading out its credentials. No user-supplied URLs or tokens go to the browser.

Connect inspects the destination, collaborators and labels. Approval requires an admin, an explicit flag and an extra review for uncertain drafts. Assignment is optional and checked against the configured collaborator list. The actual assignees come from GitHub. Review names and text before approving public issues.

Reserve the ticket under a database lock and commit before a single POST. Never automatically retry a POST. A CLI launch failure, a [rate limit rejection](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) or a definite validation refusal releases the draft for a new review. A timeout or lost response keeps the reservation. See the recovery steps below. A closed GitHub issue has no technical verification authority.

For approval, fetch the ticket detail immediately before review. Return the opaque preview value in the approval payload along with approved and reviewed. Both preview and approval read the [actual repository visibility](https://docs.github.com/en/repositories/creating-and-managing-repositories/about-repositories#about-repository-visibility), including internal repositories. Approval checks the publishing account before reserving the ticket. An unavailable user lookup leaves the draft retryable. An unverified or cached author would weaken recovery, so there is no fallback. Before sending, the API locks the ticket again, confirms the current attempt and rechecks visibility. Recovery must acquire the same lock. A changed title, body, attempt, repository ID, name or visibility triggers 409. The final check and GitHub publication are separate operations. Keep the repository visibility stable during publication. Reload and review the new text. The optional assignee field takes a connected collaborator username. This is independent of the suggested engineer. The older assign flag chooses the mapped suggestion. Do not send both.

## If a submission is interrupted

1. Choose **Sync GitHub**. A linked issue is checked against its GitHub ID. For a new submission the API records the [authenticated GitHub user](https://docs.github.com/en/rest/users/users#get-the-authenticated-user), attempt UUID and start time. Sync looks for one matching [issue](https://docs.github.com/en/rest/issues/issues#list-repository-issues) with the expected author, title, body and attempt marker. It skips pull requests and stops at 500 records or one minute before the attempt.
2. If no match is found, inspect open and closed issues on GitHub. Check for edits or a removed marker. Never release a reservation if the issue exists. Ambiguous matches and incomplete searches require operator review. Legacy reservations without an attempt ID require manual investigation.
3. When sure no issue exists, wait five minutes from the attempt and use **Recover an interrupted publication**. Confirm the manual check. The API locks the ticket, checks the same attempt and searches again. A clear result creates an audit entry and returns the ticket to review. A separate fresh approval is required to publish.

Use a user-owned token or the signed-in CLI so GitHub can identify the publishing account. The sign-in OAuth app is separate.

## Upgrading early development builds

Stop the old API and background workers first. Before applying the publication migration, run this read-only check with the database operator. It also works after migration.

~~~sql
select t.organization_id, t.id, t.repository, t.status, t.title
from clientloop.tickets t
where t.status in ('publishing', 'uncertain') and t.github_id is null
  and to_jsonb(t)->>'publication_id' is null;
~~~

If empty, continue the upgrade. For each result, inspect open and closed issues in that exact repository. The old body ended with `<!-- clientloop:TICKET_UUID -->`. Verify the original publishing account’s numeric GitHub ID, approved title, body and time using the audit trail and GitHub. Record each decision and source link in the operator log. Leave unclear attempts blocked. Never infer publication from the marker alone.

After applying the schema migrations, restore the original marker and verified author for each investigated ticket. Replace the three placeholders with the checked values. This operation does not publish or release anything.

~~~sql
update clientloop.tickets t
set publication_id=t.id,
    publication_author='<original GitHub numeric user ID>'::bigint,
    publication_started_at=(
      select max(a.created_at) from clientloop.audit_logs a
      where a.organization_id=t.organization_id and a.entity_type='ticket'
        and a.entity_id=t.id and a.action='approved'
    )
where t.organization_id='<workspace UUID>'::uuid and t.id='<ticket UUID>'::uuid
  and t.status in ('uncertain','publishing') and t.approved_by is not null
  and t.github_id is null and t.publication_id is null
  and exists (select 1 from clientloop.audit_logs a where a.organization_id=t.organization_id
    and a.entity_type='ticket' and a.entity_id=t.id and a.action='approved')
returning id, publication_started_at;
~~~

Expect one row with the correct approval time. For an existing issue, choose **Sync GitHub** and check its number and URL. For a confirmed absent issue, follow the manual recovery steps above after Sync returns no match. If the author, original content, clock or search window cannot be confirmed, keep the reservation and investigate with the repository owner.
