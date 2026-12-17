import { Link, useParams } from "react-router-dom";
import { useState } from "react";
import {
  Header,
  List,
  Section,
  Badge,
  Empty,
  Form,
  Options,
  Pending,
  Field,
  date,
} from "../../components/common";
import { useWorkspace, useRecord } from "../../hooks/workspace";
export default function Explorer() {
  const { cid } = useParams(),
    { clients, navigate } = useWorkspace();
  const id = cid || clients[0]?.id;
  return (
    <>
      <Header
        title="Memory explorer"
        sub="Review sources and test retrieval for one client."
      />
      {id ? (
        <>
          <select
            aria-label="Client"
            value={id}
            onChange={(e) => navigate("/memory/" + e.target.value)}
          >
            <Options rows={clients} />
          </select>
          <Bank key={id} id={id} />
        </>
      ) : (
        <Empty>Create a client first.</Empty>
      )}
    </>
  );
}
function Bank({ id }) {
  const { api, act, busy, me, projects } = useWorkspace(),
    base = "clients/" + id + "/memory";
  const { item, error } = useRecord(base);
  const [shared, setShared] = useState(false);
  const [result, setResult] = useState(null),
    [sync, setSync] = useState(null);
  if (!item) return <Pending error={error} />;
  const { documents, provider, policy } = item;
  const admin = me.role === "admin";
  return (
    <>
      <section className="row">
        <h2>
          {provider === "hindsight" ? "Hindsight" : "Local lexical memory"}
        </h2>
        <div className="actions">
          <Badge value={policy.enabled ? "enabled" : "disabled"} />
          {admin && (
            <button
              disabled={busy || !policy.enabled}
              onClick={() =>
                act(
                  async () => setSync(await api(base + "/sync", {})),
                  "Sync finished",
                )
              }
            >
              Sync pending
            </button>
          )}
        </div>
      </section>
      {sync && (
        <p>
          {sync.saved} saved · {sync.failed} failed
        </p>
      )}
      {admin && (
        <details>
          <summary>Memory policy</summary>
          <Form
            key={policy.enabled + ":" + policy.retention_days}
            submit={async (d) => {
              await api(
                base + "/settings",
                {
                  enabled: !!d.enabled,
                  retention_days: Number(d.retention_days),
                },
                "PATCH",
              );
              setResult(null);
            }}
          >
            <label className="check">
              <input
                type="checkbox"
                name="enabled"
                defaultChecked={policy.enabled}
              />
              Enable memory
            </label>
            <Field
              label="Retention in days"
              type="number"
              min={1}
              max={3650}
              name="retention_days"
              defaultValue={policy.retention_days}
            />
          </Form>
        </details>
      )}
      {policy.enabled && (
        <Form
          className="panel"
          label="Retrieve evidence"
          success="Search finished"
          submit={async (d) => {
            setResult(null);
            setResult(
              await api(base + "/recall", {
                ...d,
                shared,
                reflect: !shared && !!d.reflect,
              }),
            );
          }}
        >
          <div className="pair">
            <Field label="Project">
              <select
                name="project_id"
                required
                disabled={busy}
                onChange={() => setResult(null)}
              >
                <Options rows={projects.filter((p) => p.client_id === id)} />
              </select>
            </Field>
            <Field
              label="Question"
              name="query"
              disabled={busy}
              onChange={() => setResult(null)}
              placeholder="Which fix helped last time?"
            />
          </div>
          <label className="check">
            <input
              type="checkbox"
              disabled={busy}
              checked={shared}
              onChange={(e) => {
                setShared(e.target.checked);
                setResult(null);
              }}
            />{" "}
            Search only approved team lessons
          </label>
          {provider === "hindsight" && !shared && (
            <label className="check">
              <input
                type="checkbox"
                name="reflect"
                disabled={busy}
                onChange={() => setResult(null)}
              />
              Include Hindsight reflection
            </label>
          )}
        </Form>
      )}
      {result && policy.enabled && (
        <Section title="Retrieved evidence">
          {result.reflection && (
            <p>Unverified synthesis · {result.reflection}</p>
          )}
          <List
            items={result.documents}
            render={(m) =>
              m.category === "shared" ? (
                <p>Team lesson · {m.content}</p>
              ) : (
                <Link to={"/feedback/" + m.feedback_id}>{m.content}</Link>
              )
            }
          />
        </Section>
      )}
      <Section title="Source records">
        <List
          items={documents}
          render={(m) => (
            <>
              <div className="row">
                <Link to={"/feedback/" + m.feedback_id}>
                  {m.category} · {date(m.occurred_at)}
                </Link>
                <Badge value={m.expired ? "expired" : m.status} />
              </div>
              <p>{m.content}</p>
              <div className="row">
                <small>
                  {m.source_id} {m.last_error}
                </small>
                {admin && (
                  <button
                    disabled={busy}
                    onClick={() => {
                      if (
                        confirm(
                          "Delete this memory from the provider and the local ledger?",
                        )
                      )
                        act(async () => {
                          await api(base + "/" + m.id, null, "DELETE");
                          setResult(null);
                        }, "Memory deleted");
                    }}
                  >
                    Delete
                  </button>
                )}
              </div>
            </>
          )}
        />
      </Section>
    </>
  );
}
