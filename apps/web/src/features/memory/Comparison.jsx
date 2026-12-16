import { Link, useParams } from "react-router-dom";
import { useState, useEffect } from "react";
import { useWorkspace, useRecord } from "../../hooks/workspace";
import {
  Header,
  Section,
  Pending,
  Badge,
  List,
  Field,
  date,
} from "../../components/common";
import { Activities } from "../../components/Activities";
export function Activity() {
  const { runs } = useWorkspace();
  return (
    <>
      <Header
        title="Agent activity"
        sub="Open a run to inspect its evidence and decisions."
      />
      <Activities rows={runs} />
    </>
  );
}
export function Compare() {
  const { feedback, runs, api, act, busy, navigate, clients } = useWorkspace();
  const { fid } = useParams();
  const [selected, set] = useState(fid || feedback[0]?.id);
  const f = feedback.find((f) => f.id === selected);
  const latest = runs.find(
    (r) =>
      r.experiment &&
      r.feedback_id === selected &&
      r.execution_status === "complete",
  );
  if (!f)
    return (
      <>
        <Header title="Compare memory" />
        <Link to="/feedback/new">Add feedback first</Link>
      </>
    );
  return (
    <>
      <Header
        title="Compare memory"
        sub="One extraction, two decisions. Only memory on can recall or retain."
      />
      <div className="panel">
        <Field label="Feedback">
          <select value={selected} onChange={(e) => set(e.target.value)}>
            {feedback.map((f) => (
              <option key={f.id} value={f.id}>
                {f.client} · {f.original_content.slice(0, 74)}
              </option>
            ))}
          </select>
        </Field>
        <p>{f.original_content}</p>
        <div className="actions">
          {clients.find((c) => c.id === f.client_id)?.enabled ? (
            <button
              className="primary"
              disabled={busy}
              onClick={() =>
                act(async () => {
                  const r = await api("feedback/" + selected + "/process", {
                    compare: true,
                  });
                  navigate("/activity/" + r.id);
                }, "Comparison queued")
              }
            >
              Run comparison
            </button>
          ) : (
            <Link to="/memory">Enable memory for this client</Link>
          )}
          <Link to={"/feedback/" + selected}>View feedback</Link>
        </div>
      </div>
      {latest && <Run key={latest.id} rid={latest.id} embedded />}
    </>
  );
}
function Decision({ d, docs, heading, ms }) {
  const r = d.recurrence,
    dev = d.developers[0];
  return (
    <article className="panel decision">
      <div className="row">
        <h3>{heading}</h3>
        <small>{ms} ms</small>
      </div>
      <h2>{d.ticket.title}</h2>
      <dl>
        <dt>Evidence</dt>
        <dd>
          {docs.length} {docs.length === 1 ? "record" : "records"}
        </dd>
        <dt>Recurrence</dt>
        <dd>
          {r.kind} · {r.score}
        </dd>
        <dt>Priority</dt>
        <dd>
          <Badge value={d.priority.level} />
        </dd>
        <dt>Owner</dt>
        <dd>
          {dev?.name || "Unassigned"}{" "}
          {dev && "· " + Math.round(dev.confidence * 100) + "% score"}
        </dd>
      </dl>
      <p>
        {d.priority.reason} {r.reason}
      </p>
      {dev && <p>{dev.reason}</p>}
      {d.developers.length > 1 && (
        <small>
          Alternatives ·{" "}
          {d.developers
            .slice(1)
            .map((a) => a.name)
            .join(", ")}
        </small>
      )}
      {d.issue.review && <Badge value="review" />}
      {r.link_to && <Link to={"/tickets/" + r.link_to}>Review duplicate</Link>}
      <details>
        <summary>Draft preview</summary>
        <p className="pre">{d.ticket.body}</p>
      </details>
    </article>
  );
}
export function Run({ rid, embedded }) {
  const { id } = useParams();
  const { refresh, navigate, api, act, busy, tickets } = useWorkspace();
  const [refreshError, setRefreshError] = useState("");
  const { item: r, error } = useRecord("agent-runs/" + (rid || id));
  useEffect(() => {
    if (!embedded && r?.completed_at)
      refresh().catch((e) => setRefreshError(e.message));
  }, [r?.completed_at, embedded]);
  if (!r) return <Pending error={error} />;
  const x = r.result,
    paired = r.experiment;
  const existing = paired
    ? tickets.filter((ticket) => ticket.feedback_id === r.feedback_id)
    : [];
  return (
    <>
      {!embedded && (
        <Header
          title={paired ? "Memory comparison" : "Agent run"}
          sub={date(r.started_at, true) + " · " + r.execution_status}
        >
          <Link to={"/feedback/" + r.feedback_id}>View feedback</Link>
        </Header>
      )}
      {refreshError && <p role="alert">{refreshError}</p>}
      {r.error_details && (
        <p role="alert">{r.error_details}. Review the feedback and retry.</p>
      )}
      {!r.completed_at && (
        <p role="status">Processing… {r.events.at(-1)?.stage || "Queued"}</p>
      )}
      {x?.decisions && (
        <>
          <Section title={embedded ? "Latest comparison" : "Decision"}>
            <p className="muted">
              {x.model} · {x.tokens} {paired ? "shared " : ""}tokens ·{" "}
              {x.provider} · {x.latency_ms} ms total
            </p>
            {x.decisions.map((d, i) => (
              <div key={i} className={paired ? "pair results" : "results"}>
                {paired && (
                  <Decision
                    heading="Memory off"
                    ms={x.off.latency_ms}
                    d={x.off.decisions[i]}
                    docs={[]}
                  />
                )}
                <Decision
                  heading={r.memory_mode ? "Memory on" : "Memory off"}
                  ms={x.decision_ms}
                  d={d}
                  docs={x.evidence}
                />
              </div>
            ))}
          </Section>
          <div className="actions">
            {x.ticket_ids.map((t, i) => (
              <Link key={t + i} className="btn primary" to={"/tickets/" + t}>
                Review ticket {i + 1}
              </Link>
            ))}
            {existing.map((ticket) => (
              <Link
                key={ticket.id}
                className="btn"
                to={"/tickets/" + ticket.id}
              >
                View ticket · {ticket.title}
              </Link>
            ))}
            {paired && existing.length === 0 && (
              <button
                disabled={busy}
                onClick={() =>
                  act(async () => {
                    const job = await api(
                      "feedback/" + r.feedback_id + "/process",
                      {},
                    );
                    navigate("/activity/" + job.id);
                  }, "Draft requested")
                }
              >
                Create or view draft
              </button>
            )}
          </div>
          {x.retention?.failed > 0 && (
            <Link to="/memory">
              Retention pending. Retry in Memory explorer.
            </Link>
          )}
          <Section title="Retrieved evidence">
            <List
              items={x.evidence}
              empty="No past records supplied."
              render={(m) => (
                <>
                  <Link to={"/feedback/" + m.feedback_id}>
                    {m.category} · {date(m.occurred_at)}
                  </Link>
                  <p>{m.content}</p>
                </>
              )}
            />
          </Section>
          <details>
            <summary>Extracted fields</summary>
            <pre>
              {JSON.stringify(
                x.decisions.map((d) => d.issue),
                null,
                2,
              )}
            </pre>
          </details>
        </>
      )}
      {r.events.length > 0 && (
        <Section title="Execution trace">
          <div className="actions">
            {r.events.map((e) => (
              <Badge key={e.stage} value={e.stage + " · " + e.ms + " ms"} />
            ))}
          </div>
        </Section>
      )}
    </>
  );
}
