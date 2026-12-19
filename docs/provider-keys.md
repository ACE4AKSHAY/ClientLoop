# Workspace API keys

**Explore demo** is public and read-only. It displays a saved example without contacting any provider. **Local demo password** opens the editable seed and uses the operator's settings. The steps below apply to signed-in workspaces.

## Connect after GitHub sign-in

1. Open **Integrations** or **Manage API keys** on an empty Overview. Only an admin can replace or remove workspace keys. All members use the same provider accounts for that workspace.
2. In **AI extraction**, select the provider that issued your key and save it. The next analysis uses that provider. A provider key cannot be exchanged for a different vendor's key.
3. In **Hindsight memory**, save a Hindsight Cloud key. The workspace can now retain and recall records for its own projects. New accounts have no history.
4. Add a client and a project. Save a synthetic report, choose **Analyze feedback**, and check **Agent activity**. For AI alone, clear **Use memory**. A comparison requires memory.
5. Open **Memory explorer**. Confirm the provider is Hindsight and the report is retained. If eligible records remain pending, use **Sync pending**. Submit a later related report and choose **Compare memory**. Check the cited sources. A comparison uses one extraction for both decisions.

| Choice | Default model or destination | What leaves the app |
| --- | --- | --- |
| [Groq](https://console.groq.com/docs/structured-outputs) | `openai/gpt-oss-120b` | Minimized feedback for extraction |
| [OpenAI](https://platform.openai.com/docs/guides/structured-outputs) | `gpt-4o-mini` | Minimized feedback for extraction |
| [OpenRouter](https://openrouter.ai/docs/guides/features/structured-outputs) | `openai/gpt-4o-mini` | Minimized feedback via OpenRouter to its inference provider |
| Hindsight Cloud | `https://api.hindsight.ai` | Project-scoped queries, eligible records and verified fixes |

These are the supported integrations. The backend selects the URL and model. Users cannot supply an arbitrary destination. Treat feedback as potentially sensitive even after automatic redaction. Only submit data you have permission to process. GitHub publishing remains a [separate integration](github-integration.md).

## Replace or remove

Saving checks the input and encrypts it. It does not spend credits or confirm provider access. A saved badge means the key is stored. Check the first analysis or sync for authorization, model access and quota errors.

- To change AI provider, choose the new provider, enter its key and select **Replace**. Changing the dropdown alone has no effect.
- For Hindsight, rotate keys within the **same cloud project**. Changing projects does not transfer history or delete the original documents. Keep the original account available for cleanup. Never switch projects while deletion or delivery is outstanding.
- **Remove** clears the workspace credential. It neither revokes it at the provider nor deletes existing feedback, provider documents or backups. An in-flight request may finish. If a key was exposed, revoke it with the provider too.
- A personal workspace never uses operator AI keys. A pre-provisioned team can use configured server defaults until its admin saves a key for that service. Removing an override leaves the slot empty. On a local server with lexical memory enabled, search can still use local records. Hosted Hindsight operations need a Hindsight key.
- If saving is disabled, ask the operator to check [the server encryption key](deployment.md#workspace-key-storage). Never send credentials to another developer in chat, screenshots, logs or tickets.
