import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useWorkspace, useRecord } from "../../hooks/workspace";
import {
  Header,
  Section,
  NewFeedback,
  Badge,
  Dot,
  Empty,
  Pending,
  Field,
  Options,
  Form,
  ClientLink,
  date,
  List,
} from "../../components/common";
import { Activities } from "../../components/Activities";
export function InboxTable({ rows }) {
  if (!rows.length) return <Empty>No matching feedback.</Empty>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {["Client", "Feedback", "Priority", "Status", "Date"].map((l) => (
              <th key={l}>{l}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>
                <ClientLink name={r.client} id={r.client_id} />
              </td>
              <td>
                <Link className="snippet" to={"/feedback/" + r.id}>
                  {r.original_content.split(/[.!?]/)[0] || r.original_content}
                </Link>
              </td>
              <td>
                <Badge value={r.priority} />
              </td>
              <td>
                <Dot value={r.processing_status} />
              </td>
              <td>{date(r.submitted_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function Inbox() {
  const { feedback } = useWorkspace();
  const [q, setQ] = useState(""),
    [filters, set] = useState({});
  const rows = feedback.filter(
    (r) =>
      (r.original_content + " " + r.client + " " + r.project)
        .toLowerCase()
        .includes(q.toLowerCase()) &&
      Object.entries(filters).every(([k, v]) => !v || r[k] === v),
  );
  return (
    <>
      <Header title="Feedback inbox" sub={rows.length + " reports"}>
        <NewFeedback />
      </Header>
      <div className="filters">
        <input
          type="search"
          aria-label="Search feedback"
          placeholder="Search feedback"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        {Object.entries({
          client: "Client",
          project: "Project",
          priority: "Priority",
          processing_status: "Processing",
          ticket_status: "Ticket status",
        }).map(([k, label]) => (
          <select
            key={k}
            aria-label={label}
            onChange={(e) => set({ ...filters, [k]: e.target.value })}
          >
            <option value="">{label}</option>
            {[...new Set(feedback.map((r) => r[k]).filter(Boolean))].map(
              (x) => (
                <option key={x}>{x}</option>
              ),
            )}
          </select>
        ))}
      </div>
      <InboxTable rows={rows} />
    </>
  );
}
export function Compose() {
  const { clients, projects, api, navigate } = useWorkspace();
  const [cid, setClient] = useState("");
  const { item } = useRecord(cid ? "clients/" + cid : null);
  return (
    <>
      <Header
        title="New feedback"
        sub="Keep the original message for review."
      />
      {!clients.length ? (
        <Link to="/clients">Add your first client</Link>
      ) : (
        <Form
          className="panel narrow"
          label="Save feedback"
          submit={async (data) => {
            const f = await api("feedback", {
              ...data,
              confirmed: !!data.confirmed,
              contact_id: data.contact_id || null,
              external_reference: data.external_reference || null,
              attachments: data.attachments
                .split("\n")
                .map((x) => x.trim())
                .filter(Boolean),
            });
            navigate("/feedback/" + f.id);
          }}
        >
          <div className="pair">
            <Field label="Client">
              <select
                name="client_id"
                required
                value={cid}
                onChange={(e) => setClient(e.target.value)}
              >
                <Options rows={clients} />
              </select>
            </Field>
            <Field label="Project">
              <select required key={cid} name="project_id">
                <Options rows={projects.filter((p) => p.client_id === cid)} />
              </select>
            </Field>
          </div>
          {cid && !projects.some((p) => p.client_id === cid) && (
            <Link to={"/clients/" + cid}>Add a project to this client</Link>
          )}
          <div className="pair">
            <Field label="Source">
              <select name="source">
                {["manual", "email", "chat", "synthetic"].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </Field>
            <Field label="Contact">
              <select key={cid} name="contact_id">
                <Options
                  placeholder="Unspecified"
                  rows={item?.contacts || []}
                />
              </select>
            </Field>
          </div>
          <Field
            label="Source reference (optional)"
            name="external_reference"
            optional
          />
          <Field
            label="Original feedback"
            area
            name="original_content"
            placeholder="Paste an email, chat, or client note…"
            minLength={2}
            maxLength={12000}
          />
          <details>
            <summary>Attachment references</summary>
            <Field
              label="One file reference per line, up to 10"
              name="attachments"
              area
              rows={3}
              optional
            />
            <small>
              References stay in the workspace. ClientLoop never opens these
              files.
            </small>
          </details>
          <label className="check">
            <input type="checkbox" required name="confirmed" />I confirm the
            client and project are correct.
          </label>
        </Form>
      )}
    </>
  );
}
export function FeedbackDetail() {
  const { id } = useParams(),
    { api, act, busy, navigate, clients, me } = useWorkspace();
  const { item: f, error } = useRecord("feedback/" + id);
  const [memory, toggle] = useState(true);
  if (!f) return <Pending error={error} />;
  const enabled = clients.find((c) => c.id === f.client_id)?.enabled;
  return (
    <>
      <Header
        title={f.client}
        sub={f.project + " · " + f.source + " · " + date(f.submitted_at, true)}
      >
        <Link to={"/clients/" + f.client_id}>Client profile</Link>
      </Header>
      <div className="panel">
        <p className="pre">{f.original_content}</p>
        {f.external_reference && <small>{f.external_reference}</small>}
        {f.attachments?.map((ref, i) => (
          <p key={i}>Attachment · {ref}</p>
        ))}
        <div className="actions">
          <label className="check">
            <input
              type="checkbox"
              disabled={!enabled}
              checked={!!enabled && memory}
              onChange={(e) => toggle(e.target.checked)}
            />
            Use memory
          </label>
          <button
            disabled={busy}
            className="primary"
            onClick={() =>
              act(async () => {
                const r = await api("feedback/" + id + "/process", {
                  memory: !!enabled && memory,
                });
                navigate("/activity/" + r.id);
              }, "Analysis queued")
            }
          >
            Analyze feedback
          </button>
          {enabled && <Link to={"/compare/" + id}>Compare memory</Link>}
        </div>
      </div>
      {enabled && me.role === "admin" && (
        <details>
          <summary>Save a client note from this report</summary>
          <Form
            className="panel narrow"
            resetOnSuccess
            label="Save note"
            submit={(d) =>
              api("clients/" + f.client_id + "/memory/notes", {
                ...d,
                feedback_id: f.id,
                reviewed: !!d.reviewed,
              })
            }
          >
            <Field label="Category">
              <select name="category">
                <option value="preference">Preference</option>
                <option value="requirement">Confirmed requirement</option>
                <option value="decision">Project decision</option>
              </select>
            </Field>
            <Field
              label="Exact quote from the message"
              name="content"
              area
              maxLength={600}
            />
            <label className="check">
              <input name="reviewed" required type="checkbox" />I checked the
              quote and its meaning.
            </label>
            <small>
              This replaces the same category for this message. Select Sync
              pending in Memory explorer to deliver it.
            </small>
          </Form>
        </details>
      )}
      <Section title="Tickets">
        <List
          items={f.tickets}
          render={(t) => (
            <Link to={"/tickets/" + t.id}>
              {t.title} <Badge value={t.status} />
            </Link>
          )}
        />
      </Section>
      <Section title="Agent activity">
        <Activities rows={f.runs.map((r) => ({ ...r, client: f.client }))} />
      </Section>
    </>
  );
}
