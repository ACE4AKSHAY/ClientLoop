import {
  Header,
  Section,
  Form,
  Field,
  List,
  Pending,
  Badge,
  date,
} from "../../components/common";
import { useWorkspace, useRecord } from "../../hooks/workspace";
import ProviderKeys from "./ProviderKeys";
export function Integrations() {
  const { settings: s, me, api, busy, act } = useWorkspace();
  const { item: g, error } = useRecord("integrations/github/status");
  if (!g) return <Pending error={error} />;
  return (
    <>
      <Header title="Integrations" />
      {s.providers?.editable && <ProviderKeys />}
      <article className="panel">
        <div className="row">
          <h2>GitHub</h2>
          <Badge value={g.connection ? "connected" : "disconnected"} />
        </div>
        {g.connection && (
          <>
            <a href={g.connection.url}>{g.connection.repository}</a>
            <p>
              {g.connection.collaborators.length} collaborators ·{" "}
              {g.connection.labels.length} labels
            </p>
          </>
        )}
        {me.role === "admin" && (
          <div className="actions">
            {g.allowed ? (
              <button
                className="primary"
                disabled={busy}
                onClick={() =>
                  act(
                    () =>
                      api("integrations/github/connect", {
                        repository: g.allowed,
                      }),
                    "Repository checked",
                  )
                }
              >
                {g.connection ? "Refresh" : "Connect"} {g.allowed}
              </button>
            ) : (
              <p>Configure the approved repository on the server.</p>
            )}
            {g.connection && (
              <button
                disabled={busy}
                onClick={() =>
                  act(
                    () => api("integrations/github", null, "DELETE"),
                    "Disconnected",
                  )
                }
              >
                Disconnect
              </button>
            )}
          </div>
        )}
      </article>
      <Section title="Services">
        <div className="list">
          {[
            [
              "Hindsight",
              s.memory === "local"
                ? "Local lexical mode"
                : s.hindsight_configured
                  ? "Configured"
                  : "Key required",
            ],
            [
              "AI extraction",
              s.providers
                ? s.providers.ai_source === "missing"
                  ? "Key required"
                  : s.model
                : s.groq_configured
                  ? s.model
                  : "Key required",
            ],
            [
              "Supabase",
              s.auth === "supabase"
                ? "Supabase Auth"
                : s.supabase_configured
                  ? "Project configured · Local sign-in active"
                  : "Local only",
            ],
            [
              "Gmail, Slack, Microsoft Teams",
              "Unavailable · Paste content in Feedback inbox",
            ],
          ].map(([k, v]) => (
            <div className="entry row" key={k}>
              <strong>{k}</strong>
              <span>{v}</span>
            </div>
          ))}
        </div>
      </Section>
    </>
  );
}
export function Settings() {
  const { settings: s, api } = useWorkspace();
  return (
    <>
      <Header title="Settings" sub={s.name + " · " + s.role} />
      <Form
        className="panel narrow"
        disabled={s.role !== "admin"}
        submit={(d) => api("settings", d, "PATCH")}
      >
        <Field label="Workspace name" name="name" defaultValue={s.name} />
        <small>Organization ID · {s.id}</small>
      </Form>
    </>
  );
}
export function Audit() {
  const { item: logs, error } = useRecord("audit-logs");
  if (!logs) return <Pending error={error} />;
  return (
    <>
      <Header title="Audit log" sub="Latest 300 workspace actions" />
      <List
        items={logs}
        render={(e) => (
          <>
            <div className="row">
              <strong>
                {e.entity_type} · {e.action}
              </strong>
              <small>{date(e.created_at, true)}</small>
            </div>
            <small>
              {e.entity_id} · Actor {e.actor_id}
            </small>
          </>
        )}
      />
    </>
  );
}
