import { Routes, Route, Link } from "react-router-dom";
import Overview from "../features/dashboard/Overview";
import { Inbox, Compose, FeedbackDetail } from "../features/feedback/Inbox";
import { Clients, Profile } from "../features/clients/Directory";
import { Developers, Person } from "../features/developers/People";
import { Tickets, Ticket } from "../features/tickets/Tickets";
import Promises from "../features/promises/Promises";
import Explorer from "../features/memory/Explorer";
import { Compare, Run, Activity } from "../features/memory/Comparison";
import {
  Integrations,
  Settings,
  Audit,
} from "../features/integrations/Workspace";
const routes = {
  "": Overview,
  feedback: Inbox,
  "feedback/new": Compose,
  "feedback/:id": FeedbackDetail,
  clients: Clients,
  "clients/:id": Profile,
  developers: Developers,
  "developers/:id": Person,
  tickets: Tickets,
  "tickets/:id": Ticket,
  promises: Promises,
  "memory/:cid?": Explorer,
  "compare/:fid?": Compare,
  activity: Activity,
  "activity/:id": Run,
  integrations: Integrations,
  settings: Settings,
  audit: Audit,
};
export default function Router() {
  return (
    <Routes>
      {Object.entries(routes).map(([p, Page]) => (
        <Route key={p} path={"/" + p} element={<Page />} />
      ))}
      <Route path="*" element={<Link to="/">Return to overview</Link>} />
    </Routes>
  );
}
