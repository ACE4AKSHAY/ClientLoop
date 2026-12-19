import { useState } from "react";
import { Database, Sparkles } from "lucide-react";
import { useWorkspace } from "../../hooks/workspace";
import { Badge, Field } from "../../components/common";

const labels = {
  groq: "Groq",
  openai: "OpenAI",
  openrouter: "OpenRouter",
  hindsight: "Hindsight",
};

function KeyForm({ slot }) {
  const { settings, api, act, busy } = useWorkspace();
  const options = settings.providers;
  const ai = slot === "ai";
  const current = ai ? options.ai : "hindsight";
  const [provider, choose] = useState(current);
  const source = ai ? options.ai_source : options.memory_source;
  const saved = source === "workspace";
  const local = !ai && settings.memory === "local";
  const title = ai ? "AI extraction" : "Hindsight memory";
  const path = "integrations/keys/" + slot;
  const label = labels[provider];
  const Icon = ai ? Sparkles : Database;

  function submit(event) {
    event.preventDefault();
    const input = event.currentTarget.elements.namedItem("credential");
    const key = input.value.trim();
    input.value = "";
    act(() => api(path, { provider, key }, "PUT"), label + " key saved");
  }

  function remove() {
    const warning = ai
      ? "New analyses will need another key."
      : "This leaves remote memories intact. Keep access to the same Hindsight project.";
    if (
      confirm(
        "Remove the " + labels[current] + " key for this workspace? " + warning,
      )
    )
      act(() => api(path, undefined, "DELETE"), title + " key removed");
  }

  return (
    <form
      className="panel provider-key"
      aria-label={title}
      method="post"
      onSubmit={submit}
      autoComplete="off"
    >
      <div className="row">
        <h2>
          <Icon size={19} /> {title}
        </h2>
        <Badge
          value={
            saved
              ? labels[current] + " saved"
              : local
                ? "Local only"
                : source === "server"
                  ? "Server key"
                  : "No key"
          }
        />
      </div>
      {ai ? (
        <Field label="AI provider">
          <select
            value={provider}
            disabled={busy}
            onChange={(e) => choose(e.target.value)}
          >
            {Object.entries(options.models).map(([id, model]) => (
              <option key={id} value={id}>
                {labels[id]} · {model}
              </option>
            ))}
          </select>
        </Field>
      ) : (
        <p>
          Hindsight Cloud stores and retrieves project history. Use the same
          Hindsight project when replacing a key.
        </p>
      )}
      <Field
        key={provider}
        label={label + " API key"}
        type="password"
        name="credential"
        autoComplete="new-password"
        spellCheck={false}
        minLength={12}
        maxLength={1024}
        disabled={busy || !options.storage_ready}
        placeholder={saved ? "Enter a replacement key" : "Paste your API key"}
      />
      <div className="actions">
        <button className="primary" disabled={busy || !options.storage_ready}>
          {saved ? "Replace" : "Save"} {label} key
        </button>
        {saved && (
          <button type="button" disabled={busy} onClick={remove}>
            Remove {labels[current]} key
          </button>
        )}
      </div>
    </form>
  );
}

export default function ProviderKeys() {
  const { settings } = useWorkspace();
  const options = settings.providers;
  return (
    <section className="provider-settings">
      <h2>Workspace API keys</h2>
      <p>
        These keys cover everyone in {settings.name}. The server encrypts them
        and never displays them again. Saving a key makes no provider request.
      </p>
      {!options.storage_ready && (
        <p role="alert">
          Ask the server operator to configure WORKSPACE_ENCRYPTION_KEY before
          saving keys.
        </p>
      )}
      <div className="pair">
        <KeyForm slot="ai" />
        <KeyForm slot="memory" />
      </div>
    </section>
  );
}
