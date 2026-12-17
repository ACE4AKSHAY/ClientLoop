import { useState, useEffect } from "react";
import { NavLink, Link, useLocation } from "react-router-dom";
import {
  Infinity as Loop,
  House,
  MessageSquare,
  Users,
  Ticket,
  CircleCheck,
  CodeXml,
  Database,
  Layers,
  Activity,
  Puzzle,
  ScrollText,
  Settings,
  LogOut,
  Menu,
  X,
} from "lucide-react";
import { useWorkspace } from "../hooks/workspace";
import { initials } from "../components/common";
import { logout } from "../services/api";
const links = [
  ["", "Overview", House],
  ["feedback", "Feedback inbox", MessageSquare],
  ["clients", "Clients", Users],
  ["tickets", "Tickets", Ticket],
  ["promises", "Promises", CircleCheck],
  ["developers", "Developers", CodeXml],
  "Intelligence",
  ["memory", "Memory explorer", Database],
  ["compare", "Compare memory", Layers],
  ["activity", "Agent activity", Activity],
  "Workspace",
  ["integrations", "Integrations", Puzzle],
  ["audit", "Audit log", ScrollText],
  ["settings", "Settings", Settings],
];
export function Brand() {
  return (
    <Link className="brand" to="/">
      <Loop size={46} strokeWidth={2.4} />
      ClientLoop
    </Link>
  );
}
export default function Shell({ children }) {
  const { me } = useWorkspace();
  const [show, toggle] = useState(false);
  const loc = useLocation();
  useEffect(() => {
    toggle(false);
    window.scrollTo(0, 0);
    document.title =
      (links.find((l) => l[0] === loc.pathname.split("/")[1])?.[1] ||
        "Workspace") + " · ClientLoop";
  }, [loc.pathname]);
  return (
    <>
      <div className="mobileBar">
        <Brand />
        <button onClick={() => toggle(true)} aria-label="Open navigation">
          <Menu />
        </button>
      </div>
      {show && (
        <button
          className="scrim"
          aria-label="Close navigation"
          onClick={() => toggle(false)}
        />
      )}
      <aside className={show ? "shown" : ""}>
        <div className="row">
          <Brand />
          {show && (
            <button onClick={() => toggle(false)}>
              <X />
            </button>
          )}
        </div>
        <nav>
          {links.map((l) => {
            if (typeof l === "string") return <p key={l}>{l}</p>;
            const [path, label, Icon] = l;
            if (path === "audit" && me.role !== "admin") return null;
            return (
              <NavLink key={path} end={!path} to={"/" + path}>
                <Icon />
                {label}
              </NavLink>
            );
          })}
        </nav>
        <footer>
          <span className="avatar">{initials(me.name)}</span>
          {me.name}
          <button aria-label="Sign out" onClick={logout}>
            <LogOut />
          </button>
        </footer>
      </aside>
      <main>{children}</main>
    </>
  );
}
