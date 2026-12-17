# Working on ClientLoop

* Start from develop on the fork. Inspect git status and fetch upstream before integrating. Never rewrite a teammate's work. Keep experiments off develop until reviewed.
* Read PROJECT_STATUS.md, docs/product-requirements.md, docs/architecture.md and the module document first. Update the status with actual checks and missing evidence for each feature branch.
* Keep React in JavaScript. FastAPI handlers validate input, services implement rules, LangGraph sequences decisions and adapters alone call providers. Preserve source IDs and approvals.
* Use a separate local test database. Run the commands in docs/testing.md. Keep network calls opt-in. Use synthetic data for demos. Never print keys, commit environment files, or post test issues on upstream.
* Memory off cannot read or write historical evidence. A generated inference is never a verified fix. Never claim a successful issue without its GitHub response.
