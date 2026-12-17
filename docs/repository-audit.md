# Repository audit • baseline 1e60b91

The initial public main branch of ranaprathap-codes/ClientLoop and its ACE4AKSHAY fork matched. Only README.md, CONTRIBUTING.md and .gitignore had content. The React/Vite entry points, FastAPI packages, Alembic placeholder, CI workflows, license, status and design documents were empty. No executable features, contracts, dependencies, migrations or environment values existed. Keep the package layout, team credits and ignore rules. A blank LICENSE grants no new permissions. The team must choose its terms.

## Reference decisions

| Reviewed source | Decision |
| --- | --- |
| [Customer Support Memory Agent](https://github.com/chintalavikas/customer_support_memory_agent/blob/main/agent.py) | Keep per-client banks and matched on/off input. Add organization scope, explicit retention failures and source verification. |
| [LangMem support graph](https://github.com/lenaar/langmem-customer-support-agent) | Separate triage from responses. Use conditional LangGraph transitions, never a hardcoded user ID. |
| [Quackback](https://github.com/QuackbackIO/quackback) | Its inbox query and GitHub issue adapter separate filtering, destination and remote ID. Preserve this separation in Python. |
| [DEPI support retrieval](https://github.com/nour-hatem/RAG-Based-Intelligent-Support-Ticket-System-DEPI-Project) | Use bounded retrieval and abstention. Do not add FAISS or treat similarity as technical proof. |
| [Hindsight](https://hindsight.ai/oss/best-practices) | Use the v1 REST schema, stable document IDs and bounded recall. Treat reflection as interpretation. |

## Risks and controls

* Context crossing clients → enforce tenant policies, composite foreign keys and opaque bank IDs.
* Model guessing missing facts → validate structured output and require review. Keep privilege decisions in the API.
* Duplicate public posts → reserve a draft before dispatch and reconcile uncertain responses.
* Data disclosure → private schema, server credentials, synthetic demonstration, approval before GitHub.
* Quota failures → explicit provider status and bounded calls. Do not claim a successful live comparison after provider failure.
* Concurrent team work → branch from develop, test feature commits, fetch teammate main before merging.
