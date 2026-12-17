import { Link } from "react-router-dom";
import { useWorkspace } from "../../hooks/workspace";
import {
  Header,
  Field,
  Form,
  List,
  Section,
  Badge,
  Options,
} from "../../components/common";
export default function Promises() {
  const { promises, feedback, api, act, busy } = useWorkspace();
  return (
    <>
      <Header
        title="Promises"
        sub="Track confirmed commitments and deadlines."
      />
      <List
        items={promises}
        render={(p) => (
          <>
            <div className="row">
              <Link to={"/feedback/" + p.source_feedback_id}>{p.client}</Link>
              <Badge value={p.progress} />
              <span>{p.deadline || "No deadline"}</span>
            </div>
            <p>{p.description}</p>
            <div className="actions">
              <small>
                {p.owner ||
                  (p.responsible_user_id
                    ? "Assigned to a teammate"
                    : "Unassigned")}
              </small>
              {p.ticket_id && (
                <Link to={"/tickets/" + p.ticket_id}>View ticket</Link>
              )}
              {p.status === "pending" && (
                <>
                  {!p.responsible_user_id && (
                    <button
                      disabled={busy}
                      onClick={() =>
                        act(() =>
                          api(
                            "promises/" + p.id,
                            { status: "pending", take_ownership: true },
                            "PATCH",
                          ),
                        )
                      }
                    >
                      Assign to me
                    </button>
                  )}
                  <button
                    disabled={busy}
                    onClick={() =>
                      act(() =>
                        api(
                          "promises/" + p.id,
                          { status: "completed" },
                          "PATCH",
                        ),
                      )
                    }
                  >
                    Mark complete
                  </button>
                </>
              )}
            </div>
          </>
        )}
      />
      <Section title="Add commitment">
        <Form
          resetOnSuccess
          className="panel narrow"
          submit={(d) =>
            api("promises", {
              ...d,
              deadline: d.deadline || null,
              take_ownership: true,
            })
          }
        >
          <Field label="Source feedback">
            <select name="feedback_id" required>
              <Options rows={feedback} name="original_content" />
            </select>
          </Field>
          <Field label="Confirmed commitment" name="description" />
          <Field
            label="Deadline (optional)"
            optional
            type="date"
            name="deadline"
          />
        </Form>
      </Section>
    </>
  );
}
