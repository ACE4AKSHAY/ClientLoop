# Agent workflow

Each issue includes every required array, even when empty. If Groq rejects its own structured output with HTTP 400 and `json_validate_failed`, the extractor retries once with a list of required field names. The same two-attempt budget covers network errors and throttling. Rejected output is discarded. A second rejection stops the run before memory or ticket writes.

Intake requires a valid client/project relationship and a verified contact or explicit confirmation. The original message stays intact in PostgreSQL. Only minimized text reaches the extraction provider. Client, project, contact and source IDs come from validated records outside the prompt.

Groq returns strict JSON with up to five issues. Pydantic validates fields and rejects unknown ones. Missing facts stay null. Commitments must quote the message. An issue with confidence below 0.70, an ambiguous category or missing summary requires review. Severity measures impact and urgency measures time pressure. The model has no tools and cannot assign privileges or publish tickets.

The graph validates, extracts, optionally recalls, assesses, drafts and optionally retains. The assessment node uses separate recurrence, priority, developer ranking and ticket rendering functions. Approval and publication are separate user-driven transactions. A duplicate points to an existing issue. A failed retention leaves a retryable record. Events show completed steps and durations. Jobs execute in FastAPI background tasks with database status, so an interrupted process requires retry after the stale-run timeout.

Compare shares one extraction and the same operational developer snapshot. The off decision receives an empty evidence list and no historical assignment data. The on decision uses bounded recall excluding the current feedback. Only the on branch can retain, and neither comparison creates a draft. Show one shared model token count. The off duration includes extraction and the off decision. The paired decision duration includes extraction, retrieval and both rule evaluations. A comparison measures the effect of evidence on decisions, not extraction variance.

Scoring starts with 30% frequency, 25% normalized term overlap within semantic results, 20% feature, 15% explicitly shared cause and 10% open or resolved history. Scores are heuristics, not calibrated probabilities. A match after a verified fix is a possible regression pending investigation.

A developer records a resolution with root cause, technical explanation, changes and testing evidence. Only admin verification can create a resolution memory. A later customer confirmation is a separate admin action. Qualifying evidence links the source ticket, feedback and developer. Promise dates are retained only when an ISO date is present in the quoted text. Confirm other dates manually. Completed or cancelled commitments are excluded from new decisions.

A matching exact report with an open ticket links to the existing work. A reopening requires a recorded close followed by an open observation, both before the message. Repeated open observations preserve the first reopening time after the last close. A verified fix that predates a later matching complaint can support a possible regression. Other repeats can be recurring or recurring unresolved. A similar feature alone is insufficient. Reprocessing a resolved message preserves its resolution and ticket. Results with timeline_checked absent are older analyses and should be rerun for date-sensitive decisions.

Before writing drafts, retaining documents or delivering a batch, workers lock their active run. Progress and completion writes also require a queued or running record. Recovery prevents a late worker from overwriting the feedback status or resuming delivery.
