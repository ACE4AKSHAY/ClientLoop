import { Link, useParams } from "react-router-dom";
import { useWorkspace, useRecord } from "../../hooks/workspace";
import {
  Header,
  ClientLink,
  Form,
  Field,
  List,
  Section,
  Badge,
  Pending,
} from "../../components/common";
import { InboxTable } from "../feedback/Inbox";
export function Clients() {
  const { clients, navigate, api } = useWorkspace();
  return (
    <>
      <Header title="Clients" sub={clients.length + " clients"} />
      <List
        items={clients}
        render={(c) => (
          <div className="row">
            <ClientLink name={c.name} id={c.id} />
            <small>
              {c.industry} · {c.feedback_count} reports
            </small>
            <Badge value={c.enabled ? "memory on" : "memory off"} />
          </div>
        )}
      />
      <Section title="Add client">
        <Form
          className="panel narrow"
          submit={async (d) => {
            const c = await api("clients", d);
            navigate("/clients/" + c.id);
          }}
          label="Create client"
        >
          <div className="pair">
            <Field label="Client name" name="name" />
            <Field label="Industry" name="industry" />
          </div>
          <Field label="Preferences (optional)" optional name="preferences" />
        </Form>
      </Section>
    </>
  );
}
export function Profile() {
  const { id } = useParams(),
    { api, feedback, promises, tickets, me } = useWorkspace();
  const { item: c, error } = useRecord("clients/" + id);
  if (!c) return <Pending error={error} />;
  return (
    <>
      <Header
        title={c.name}
        sub={c.industry + " · " + (c.preferences || "No recorded preferences")}
      >
        <Link to={"/memory/" + id}>Memory {c.enabled ? "on" : "off"}</Link>
      </Header>
      <div className="pair">
        <div>
          <Section title="Projects">
            <List
              items={c.projects}
              render={(p) => (
                <>
                  {p.name} <small>{p.repository_url}</small>
                </>
              )}
            />
          </Section>
          <details open={!c.projects.length}>
            <summary>Add project</summary>
            <Form
              submit={(d) =>
                api("projects", {
                  ...d,
                  client_id: id,
                  repository_url: d.repository_url || null,
                })
              }
              resetOnSuccess
              label="Create project"
            >
              <Field label="Project name" name="name" />
              <Field
                label="Repository (owner/repo)"
                placeholder="Optional"
                name="repository_url"
                optional
              />
            </Form>
          </details>
        </div>
        <div>
          <Section title="Contacts">
            <List
              items={c.contacts}
              render={(x) => (
                <>
                  {x.name} · {x.role} <small>{x.email}</small>
                </>
              )}
            />
          </Section>
          {me.role === "admin" && (
            <details>
              <summary>Add contact</summary>
              <Form
                resetOnSuccess
                submit={(d) =>
                  api("clients/" + id + "/contacts", {
                    ...d,
                    is_verified: !!d.is_verified,
                  })
                }
              >
                <Field label="Name" name="name" />
                <Field label="Email" type="email" name="email" />
                <Field label="Role" name="role" />
                <label className="check">
                  <input type="checkbox" name="is_verified" />
                  Identity verified
                </label>
              </Form>
            </details>
          )}
        </div>
      </div>
      <Section title="Feedback timeline">
        <InboxTable rows={feedback.filter((f) => f.client_id === id)} />
      </Section>
      <Section title="Tickets">
        <List
          items={tickets.filter((t) => t.client_id === id)}
          render={(t) => (
            <Link to={"/tickets/" + t.id}>
              {t.title} <Badge value={t.status} />
            </Link>
          )}
        />
      </Section>
      <Section title="Resolution history">
        <List
          items={c.resolutions}
          render={(r) => (
            <>
              <Badge value={r.verified ? "verified" : "unverified"} />{" "}
              {r.developer} · {r.resolution_description}
            </>
          )}
        />
      </Section>
      <Section title="Outstanding promises">
        <List
          items={promises.filter(
            (p) => p.client_id === id && p.status === "pending",
          )}
          render={(p) => (
            <Link to="/promises">
              {p.description} · {p.deadline || "No deadline"}
            </Link>
          )}
        />
      </Section>
    </>
  );
}
