const base = (import.meta.env.VITE_API_URL || "") + "/api/v1/";
let supabase;
let localToken;
export async function api(path, data, method) {
  const token = supabase
    ? (await supabase.auth.getSession()).data.session?.access_token
    : localToken;
  const headers = {};
  if (token) headers.Authorization = "Bearer " + token;
  if (data) headers["Content-Type"] = "application/json";
  const r = await fetch(base + path, {
    method: method || (data ? "POST" : "GET"),
    headers,
    body: data ? JSON.stringify(data) : undefined,
  });
  if (r.status === 401 && path !== "login") {
    sessionStorage.removeItem("clientloop");
    window.dispatchEvent(new Event("sessionExpired"));
  }
  if (!r.ok)
    throw new Error(
      (await r.json().catch(() => null))?.detail ||
        "Request failed. Try again.",
    );
  return r.json();
}
export async function start() {
  localToken = sessionStorage.getItem("clientloop");
  const cfg = await api("config");
  if (cfg.mode === "supabase") {
    const { createClient } = await import("@supabase/supabase-js");
    supabase = createClient(cfg.url, cfg.key, { auth: { flowType: "pkce" } });
    return {
      mode: cfg.mode,
      authenticated: Boolean((await supabase.auth.getSession()).data.session),
    };
  }
  return { mode: cfg.mode, authenticated: Boolean(localToken) };
}
export async function login(password) {
  if (supabase) {
    const { error } = await supabase.auth.signInWithOAuth({
      provider: "github",
      options: { redirectTo: location.origin },
    });
    if (error) throw error;
    return;
  }
  localToken = (await api("login", { password })).access_token;
  sessionStorage.setItem("clientloop", localToken);
}
export async function logout() {
  try {
    if (supabase) await supabase.auth.signOut({ scope: "local" });
    else await api("logout", {});
  } finally {
    sessionStorage.removeItem("clientloop");
    location.replace("/");
  }
}
export async function loadData() {
  const paths = [
    "clients",
    "projects",
    "developers",
    "feedback",
    "tickets",
    "promises",
    "agent-runs",
    "settings",
    "me",
  ];
  return Object.fromEntries(
    await Promise.all(paths.map(async (path) => [path, await api(path)])),
  );
}
