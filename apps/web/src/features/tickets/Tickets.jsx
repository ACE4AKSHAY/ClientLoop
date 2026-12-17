import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useWorkspace, useRecord } from "../../hooks/workspace";
import {
  Header,
  Section,
  List,
  Badge,
  Dot,
  Form,
  Field,
  Options,
  Pending,
} from "../../components/common";
import { IssuePreview } from "../../components/IssuePreview";
export function Tickets() {
  const { tickets } = useWorkspace();
  return (
    <>
      <Header
        title="Tickets"
        sub="Review drafts, publish approved issues and verify fixes."
      />
      <List
        items={tickets}
        render={(t) => (
          <div className="row">
            <Link to={"/tickets/" + t.id}>{t.title}</Link>
            <small>{t.client}</small>
            <Badge value={t.priority} />
            <Dot value={t.status} />
          </div>
        )}
      />
    </>
  );
}
export function Ticket() {
  const { id } = useParams(),
    { me, act, api, busy, developers, refresh } = useWorkspace();
  const base = "tickets/" + id;
  const { item: t, error } = useRecord(base);
  const { item: gh } = useRecord("integrations/github/status");
  const [staleDraft, setStaleDraft] = useState(null);
  if (!t) return <Pending error={error} />;
  const dev = t.assignments[0],
    draft = ["draft", "review"].includes(t.status),
    admin = me.role === "admin";
  const target = t.repository || gh?.connection?.repository;
  return (
    <>
      <Header title={t.title} sub={t.client + " · " + t.project}>
        <Badge value={t.priority} />
        <Dot value={t.status} />
      </Header>
      <div className="pair">
        <article className="panel">
          <div className="row">
            <h3>Issue preview</h3>
            <Link to={"/feedback/" + t.feedback_id}>Source</Link>
          </div>
          <IssuePreview body={t.body} />
        </article>
        <div>
          <article className="panel">
            <h3>{dev?.name || "No recommended owner"}</h3>
            {dev && <p>{dev.assignment_reason}</p>}
            {t.github_issue_url && (
              <a target="_blank" rel="noreferrer" href={t.github_issue_url}>
                {t.repository} #{t.github_issue_number} · {t.sync_status}
              </a>
            )}
            {t.github_id && (
              <p>
                Assigned on GitHub ·{" "}
                {t.github_assignees?.join(", ") || "Unassigned"}
              </p>
            )}
            {t.last_error && <p role="alert">{t.last_error}</p>}
            {admin && t.approved_by && (
              <button
                disabled={busy}
                onClick={() =>
                  act(() => api(base + "/sync", {}), "Issue synchronized")
                }
              >
                Sync GitHub
              </button>
            )}
            {admin &&
              t.publication_id &&
              ["uncertain", "publishing"].includes(t.status) && (
                <details>
                  <summary>Recover an interrupted publication</summary>
                  <p>
                    Try Sync GitHub first. After five minutes, inspect open and
                    closed issues in {t.repository}. A duplicate can result if
                    the issue exists.
                  </p>
                  <Form
                    key={t.publication_id}
                    label="Return to review"
                    submit={(d) =>
                      api(base + "/recover", {
                        publication_id: t.publication_id,
                        checked_repository: !!d.checked,
                      })
                    }
                  >
                    <label className="check">
                      <input type="checkbox" name="checked" required />I checked
                      GitHub and confirmed no issue was created.
                    </label>
                  </Form>
                </details>
              )}
            {draft && admin && (
              <>
                <details>
                  <summary>Edit draft</summary>
                  <Form
                    key={JSON.stringify([t.id, t.title, t.body])}
                    submit={(d) => api(base, d, "PATCH")}
                  >
                    <Field label="Title" name="title" defaultValue={t.title} />
                    <Field
                      label="Body"
                      name="body"
                      area
                      rows={14}
                      defaultValue={t.body}
                    />
                  </Form>
                </details>
                {t.preview_error && <p role="alert">{t.preview_error}</p>}
                {t.preview &&
                gh?.connection &&
                target.toLowerCase() ===
                  gh.connection.repository.toLowerCase() ? (
                  <Form
                    key={t.preview}
                    disabled={staleDraft === t}
                    label="Approve and publish"
                    submit={async (d) => {
                      try {
                        await api(base + "/approve", {
                          approved: true,
                          preview: t.preview,
                          reviewed: true,
                          assignee: d.assignee || null,
                        });
                      } catch (error) {
                        try {
                          await refresh();
                        } catch {
                          setStaleDraft(t);
                          throw new Error(
                            error.message +
                              " Workspace refresh failed. Reload and check Sync GitHub before trying again.",
                          );
                        }
                        throw error;
                      }
                    }}
                  >
                    <p>
                      {
                        {
                          public: "Public",
                          private: "Private",
                          internal: "Internal",
                        }[t.destination.visibility]
                      }{" "}
                      issue on <strong>{t.destination.repository}</strong>
                    </p>
                    <Field label="GitHub assignee">
                      <select name="assignee" defaultValue="">
                        <option value="">Leave unassigned</option>
                        {gh.connection.collaborators.map((name) => (
                          <option key={name} value={name}>
                            {name}
                          </option>
                        ))}
                      </select>
                    </Field>
                    <label className="check">
                      <input required type="checkbox" />I reviewed the content
                      and approve publishing this issue.
                    </label>
                  </Form>
                ) : (
                  <Link to="/integrations">Connect the project repository</Link>
                )}
                <button
                  disabled={busy}
                  onClick={() => {
                    if (confirm("Reject this draft?"))
                      act(() => api(base + "/reject", {}), "Draft rejected");
                  }}
                >
                  Reject draft
                </button>
              </>
            )}
            {!admin && draft && <p>Awaiting workspace admin review.</p>}
          </article>
          {["open", "closed", "verified", "confirmed"].includes(t.status) && (
            <details>
              <summary>Record resolution</summary>
              <Form
                label="Mark resolved"
                submit={(d) =>
                  api(base + "/resolve", {
                    ...d,
                    changed_components: d.changed_components
                      .split(",")
                      .map((x) => x.trim()),
                  })
                }
              >
                <Field label="Developer">
                  <select name="developer_id" required>
                    <Options
                      rows={developers.filter((d) =>
                        d.project_ids.includes(t.project_id),
                      )}
                    />
                  </select>
                </Field>
                {Object.entries({
                  root_cause: "Root cause",
                  technical_explanation: "Technical explanation",
                  resolution_description: "Fix",
                  changed_components: "Changed components",
                  testing_evidence: "Testing evidence",
                  recurrence_info: "Recurrence notes",
                }).map(([k, l]) => (
                  <Field
                    key={k}
                    label={l}
                    optional={k === "recurrence_info"}
                    name={k}
                  />
                ))}
              </Form>
            </details>
          )}
          <Section title="Resolutions">
            <List
              items={t.resolutions}
              render={(r) => (
                <>
                  <Badge
                    value={
                      r.client_confirmed
                        ? "confirmed"
                        : r.verified
                          ? "verified"
                          : "unverified"
                    }
                  />
                  <p>{r.root_cause}</p>
                  <p>{r.resolution_description}</p>
                  <small>
                    {r.testing_evidence} {r.verification_source}
                  </small>
                  {r.verified && admin && (
                    <details>
                      <summary>Share a technical lesson with the team</summary>
                      <Form
                        resetOnSuccess
                        label="Save team note"
                        submit={(d) =>
                          api("clients/" + t.client_id + "/memory/notes", {
                            ...d,
                            reviewed: !!d.reviewed,
                            category: "shared",
                            feedback_id: t.feedback_id,
                            resolution_id: r.id,
                          })
                        }
                      >
                        <Field
                          label="General lesson without client details"
                          name="content"
                          area
                          maxLength={600}
                        />
                        <label className="check">
                          <input required type="checkbox" name="reviewed" />I
                          removed names, private data and identifiers.
                        </label>
                        <small>
                          One team note per fix. Deliver it using Sync pending
                          in Memory explorer.
                        </small>
                      </Form>
                    </details>
                  )}
                  {!r.verified && admin && (
                    <Form
                      label="Verify fix"
                      submit={(d) => api("resolutions/" + r.id + "/verify", d)}
                    >
                      <Field
                        label="Verification source"
                        name="verification_source"
                      />
                    </Form>
                  )}
                  {admin &&
                    t.status === "verified" &&
                    t.resolutions[0]?.id === r.id &&
                    r.verified &&
                    !r.client_confirmed && (
                      <button
                        disabled={busy}
                        onClick={() =>
                          act(
                            () => api("resolutions/" + r.id + "/confirm", {}),
                            "Confirmation recorded",
                          )
                        }
                      >
                        Record client confirmation
                      </button>
                    )}
                </>
              )}
            />
          </Section>
        </div>
      </div>
    </>
  );
}
