# Data flow

~~~mermaid
flowchart LR
  Web[React workspace] --> API[FastAPI]
  API --> Auth[Supabase Auth]
  API --> DB[(Scoped PostgreSQL)]
  API --> Graph[LangGraph]
  Graph --> Groq[Structured extraction]
  Graph --> Recall[Hindsight recall]
  Recall --> Check[Validate source IDs]
  DB --> Check
  Check --> Rules[Recurrence, priority, developer]
  Rules --> Draft[Draft]
  Draft --> Review{Human approval}
  Review -->|Approved| GH[GitHub Issues]
  Review -->|Rejected| DB
  GH --> DB
  DB --> Verify[Technical verification]
  Verify --> Retain[Hindsight retain]
~~~

The memory-off path skips recall and retention. Both paths use the same current case and project roster. See [architecture](architecture.md) and [agent workflow](agent-workflow.md) for implementation details.
