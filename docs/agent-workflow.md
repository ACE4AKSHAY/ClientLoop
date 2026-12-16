# Agent workflow

Intake requires a valid client/project relationship and a verified contact or explicit confirmation. The original message stays intact in PostgreSQL. Only minimized text reaches the extraction provider. Client, project, contact and source IDs come from validated records outside the prompt.

Groq returns strict JSON with up to five issues. Pydantic validates fields and rejects unknown ones. Missing facts stay null. Commitments must quote the message. An issue with confidence below 0.70, an ambiguous category or missing summary requires review. Severity measures impact and urgency measures time pressure. The model has no tools and cannot assign privileges or publish tickets.
