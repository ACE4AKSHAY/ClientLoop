import { Link } from "react-router-dom";
import { Plus, ArrowRight } from "lucide-react";
import { useWorkspace } from "../hooks/workspace";
export function Header({ title, sub, children }) {
  return (
    <header>
      <div>
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      <div className="actions">{children}</div>
    </header>
  );
}
export function NewFeedback() {
  return (
    <Link className="btn primary" to="/feedback/new">
      <Plus />
      New feedback
    </Link>
  );
}
export function Section({ title, to, link, children }) {
  return (
    <section>
      <div className="row">
        <h2>{title}</h2>
        {to && (
          <Link to={to}>
            {link}
            <ArrowRight size={18} />
          </Link>
        )}
      </div>
      {children}
    </section>
  );
}
export function Badge({ value }) {
  return (
    <span className={"badge " + (value || "").replaceAll(" ", "-")}>
      {value || "Unrated"}
    </span>
  );
}
export function Dot({ value }) {
  return (
    <span className={"dot " + (value || "").replaceAll(" ", "-")}>
      {value?.[0]?.toUpperCase() + value?.slice(1)}
    </span>
  );
}
export function Empty({ children }) {
  return <div className="empty">{children || "No records yet."}</div>;
}
export function Pending({ error }) {
  return (
    <p role={error ? "alert" : "status"} className="empty">
      {error || "Loading…"}
    </p>
  );
}
export function Field({ label, area, optional, children, ...props }) {
  const input = { required: !optional, ...props };
  return (
    <label>
      {label}
      {children ||
        (area ? <textarea rows={5} {...input} /> : <input {...input} />)}
    </label>
  );
}
export function Options({ rows, placeholder = "Choose…", name = "name" }) {
  return (
    <>
      <option value="">{placeholder}</option>
      {rows.map((r) => (
        <option key={r.id} value={r.id}>
          {r[name]}
        </option>
      ))}
    </>
  );
}
export function Form({
  children,
  submit,
  label = "Save",
  success,
  resetOnSuccess = false,
  className = "",
  disabled = false,
}) {
  const { act, busy } = useWorkspace();
  return (
    <form
      className={className}
      onSubmit={(e) => {
        e.preventDefault();
        const form = e.currentTarget;
        const data = Object.fromEntries(new FormData(form));
        act(async () => {
          await submit(data);
          if (resetOnSuccess && form.isConnected) form.reset();
        }, success);
      }}
    >
      {children}
      <button className="primary" disabled={disabled || busy}>
        {busy ? "Working…" : label}
      </button>
    </form>
  );
}
export function date(when, full = false) {
  if (!when) return "No date";
  return new Date(when).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    ...(full ? { hour: "numeric", minute: "2-digit" } : {}),
  });
}
export const initials = (name) =>
  name
    ?.replace("&", " ")
    .split(/\s+|(?=[A-Z])/)
    .filter(Boolean)
    .slice(0, 2)
    .map((x) => x[0])
    .join("")
    .toUpperCase() || "?";
export function ClientLink({ name, id }) {
  return (
    <Link to={"/clients/" + id} className="client">
      <span
        className={
          "avatar tone" +
          (Math.floor((name.toUpperCase().charCodeAt(0) - 65) / 5) % 3)
        }
      >
        {initials(name)}
      </span>
      {name}
    </Link>
  );
}
export function List({ items, render, empty }) {
  return items.length ? (
    <div className="list">
      {items.map((i) => (
        <div key={i.id} className="entry">
          {render(i)}
        </div>
      ))}
    </div>
  ) : (
    <Empty>{empty}</Empty>
  );
}
