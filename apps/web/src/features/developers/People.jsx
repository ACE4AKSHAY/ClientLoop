import { Link, useParams } from "react-router-dom";
import { useWorkspace, useRecord } from "../../hooks/workspace";
import {
  Header,
  Form,
  Field,
  Options,
  List,
  Section,
  Badge,
  Pending,
} from "../../components/common";
export function Developers() {
  const { developers, projects, api, me } = useWorkspace();
  return (
    <>
      <Header title="Developers" />
      <List
        items={developers}
        render={(d) => (
          <div className="row">
            <Link to={"/developers/" + d.id}>{d.name}</Link>
            <span>{d.skills.join(", ")}</span>
            <small>
              Workload {d.workload + d.active_tickets} · {d.verified_count}{" "}
              verified
            </small>
            <Badge value={d.available ? "available" : "away"} />
          </div>
        )}
      />
      {me.role === "admin" && (
        <Section title="Register developer">
          <Form
            className="panel narrow"
            label="Add developer"
            resetOnSuccess
            submit={(d) =>
              api("developers", {
                ...d,
                github_username: d.github_username || null,
                project_ids: [d.project_id],
                project_id: undefined,
                skills: d.skills
                  .split(",")
                  .map((x) => x.trim())
                  .filter(Boolean),
                workload: Number(d.workload),
                available: !!d.available,
                repo_owner: !!d.repo_owner,
              })
            }
          >
            <div className="pair">
              <Field label="Name" name="name" />
              <Field label="GitHub username" name="github_username" optional />
            </div>
            <Field label="Skills, separated by commas" name="skills" />
            <div className="pair">
              <Field label="Project">
                <select name="project_id" required>
                  <Options rows={projects} />
                </select>
              </Field>
              <Field
                label="Other active tasks"
                name="workload"
                type="number"
                min="0"
                defaultValue={0}
              />
            </div>
            <div className="actions">
              <label className="check">
                <input type="checkbox" name="available" defaultChecked />
                Available
              </label>
              <label className="check">
                <input name="repo_owner" type="checkbox" />
                Repository owner
              </label>
            </div>
          </Form>
        </Section>
      )}
    </>
  );
}
export function Person() {
  const { id } = useParams(),
    { projects, api, me } = useWorkspace();
  const { item: d, error } = useRecord("developers/" + id);
  if (!d) return <Pending error={error} />;
  return (
    <>
      <Header title={d.name} sub={d.skills.join(" · ")} />
      <p>
        {d.github_username || "No GitHub mapping"} · Workload{" "}
        {d.active_tickets + d.workload} · {d.available ? "Available" : "Away"}
      </p>
      {me.role === "admin" && (
        <details>
          <summary>Update availability</summary>
          <Form
            key={d.workload + ":" + d.available}
            submit={(v) =>
              api(
                "developers/" + id,
                { workload: Number(v.workload), available: !!v.available },
                "PATCH",
              )
            }
          >
            <Field
              label="Other active tasks"
              name="workload"
              type="number"
              min="0"
              defaultValue={d.workload}
            />
            <label className="check">
              <input
                name="available"
                type="checkbox"
                defaultChecked={d.available}
              />{" "}
              Available for new work
            </label>
          </Form>
        </details>
      )}
      <Section title="Projects">
        <List
          items={projects.filter((p) => d.project_ids.includes(p.id))}
          render={(p) => p.name}
        />
      </Section>
      <Section title="Assignments and recommendations">
        <List
          items={d.assignments}
          render={(a) => (
            <>
              <Link to={"/tickets/" + a.ticket_id}>{a.title}</Link>
              <p>{a.assignment_reason}</p>
            </>
          )}
        />
      </Section>
      <Section title="Verified resolutions">
        <List items={d.resolutions} render={(r) => r.resolution_description} />
      </Section>
    </>
  );
}
