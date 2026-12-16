import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, start, login, logout, loadData } from "../services/api";
import { Workspace } from "../hooks/workspace";
import { Pending } from "../components/common";
import Shell, { Brand } from "../layouts/Shell";
import Router from "./router";
export default function App() {
  const [auth, setAuth] = useState(null),
    [data, setData] = useState(null),
    [error, fail] = useState(""),
    [busy, setBusy] = useState(false),
    [notice, note] = useState(""),
    [revision, tick] = useState(0);
  const navigate = useNavigate();
  async function refresh() {
    const d = await loadData();
    setData(d);
    tick((x) => x + 1);
  }
  useEffect(() => {
    start()
      .then(async (state) => {
        setAuth(state);
        if (state.authenticated) await refresh();
      })
      .catch((e) => fail(e.message));
    const expire = () => {
      setData(null);
      setAuth((x) => ({ ...x, authenticated: false }));
      fail("Your session expired. Sign in again.");
    };
    window.addEventListener("sessionExpired", expire);
    return () => window.removeEventListener("sessionExpired", expire);
  }, []);
  useEffect(() => {
    if (!notice) return;
    const id = setTimeout(() => note(""), 3500);
    return () => clearTimeout(id);
  }, [notice]);
  async function act(fn, message = "Saved") {
    if (busy) return;
    setBusy(true);
    fail("");
    note("");
    try {
      await fn();
      await refresh();
      note(message);
    } catch (e) {
      fail(e.message);
    } finally {
      setBusy(false);
    }
  }
  if (!auth) return <Pending error={error} />;
  if (!auth.authenticated)
    return (
      <main className="signin">
        <div>
          <Brand />
          <h1>Sign in</h1>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setBusy(true);
              fail("");
              try {
                await login(new FormData(e.currentTarget).get("password"));
                if (auth.mode === "local") {
                  setAuth({ ...auth, authenticated: true });
                  await refresh();
                }
              } catch (err) {
                fail(err.message);
              } finally {
                setBusy(false);
              }
            }}
          >
            {auth.mode === "local" ? (
              <label>
                Local demo password
                <input
                  name="password"
                  autoComplete="current-password"
                  type="password"
                  required
                />
              </label>
            ) : null}
            {error && <p role="alert">{error}</p>}
            <button disabled={busy} className="primary">
              {auth.mode === "local"
                ? "Open workspace"
                : "Continue with GitHub"}
            </button>
          </form>
        </div>
      </main>
    );
  if (!data)
    return (
      <div className="empty">
        <Pending error={error} />
        {error && <button onClick={logout}>Sign out</button>}
      </div>
    );
  return (
    <Workspace.Provider
      value={{
        ...data,
        runs: data["agent-runs"],
        act,
        api,
        refresh,
        busy,
        revision,
        navigate,
      }}
    >
      <Shell>
        <Router />
        {(error || notice) && (
          <button
            role={error ? "alert" : "status"}
            className="toast"
            onClick={() => {
              fail("");
              note("");
            }}
          >
            {error || notice}
          </button>
        )}
      </Shell>
    </Workspace.Provider>
  );
}
