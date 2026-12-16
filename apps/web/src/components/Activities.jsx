import { Link } from "react-router-dom";
import { Layers, CodeXml, CircleCheck } from "lucide-react";
import { List, date } from "./common";
export function Activities({ rows }) {
  return (
    <List
      items={rows}
      empty="Analyze feedback to see the first run."
      render={(r) => {
        const Icon = r.experiment
          ? Layers
          : r.execution_status === "complete"
            ? CircleCheck
            : CodeXml;
        const text =
          r.execution_status === "complete"
            ? (r.experiment
                ? "Compared memory on and off for "
                : "Analyzed feedback from ") +
              r.client +
              "."
            : r.client + " · " + r.execution_status;
        return (
          <Link className="activity" to={"/activity/" + r.id}>
            <span>
              <Icon />
            </span>
            {text}
            <time>{date(r.started_at, true)}</time>
          </Link>
        );
      }}
    />
  );
}
