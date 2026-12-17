const base = (import.meta.env.VITE_API_URL || "") + "/api/v1/";
let supabase;
let localToken;
export async function api(path, data, method) {
  const token =
    path === "config" || path === "login"
      ? null
      : localToken ||
        (await supabase?.auth.getSession())?.data.session?.access_token;
  const headers = {};
  if (token) headers.Authorization = "Bearer " + token;
  if (data) headers["Content-Type"] = "application/json";
  const r = await fetch(base + path, {
    method: method || (data ? "POST" : "GET"),
    headers,
    body: data ? JSON.stringify(data) : undefined,
  });
  if (r.status === 401 && path !== "login") {
    localToken = null;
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
  const cfg = await api("config");
  localToken =
    cfg.mode === "local" ? sessionStorage.getItem("clientloop") : null;
  if (cfg.url && cfg.key) {
    const { createClient } = await import("@supabase/supabase-js");
    supabase = createClient(cfg.url, cfg.key, {
      auth: {
        flowType: "pkce",
        detectSessionInUrl: true,
        storage: sessionStorage,
      },
    });
    const callback = new URL(location.href);
    const { data, error } = await supabase.auth.getSession();
    const failed =
      error ||
      callback.searchParams.has("error") ||
      new URLSearchParams(callback.hash.slice(1)).has("error") ||
      (callback.searchParams.has("code") && !data.session);
    if (failed) history.replaceState(null, "", callback.pathname);
    return {
      mode: cfg.mode,
      github: true,
      authenticated: Boolean(localToken || data.session),
      error: failed
        ? "GitHub sign-in did not finish. Try again in this tab."
        : "",
    };
  }
  return { mode: cfg.mode, authenticated: Boolean(localToken) };
}
export async function loginWithGitHub() {
  sessionStorage.removeItem("clientloop");
  localToken = null;
  const { error } = await supabase.auth.signInWithOAuth({
    provider: "github",
    options: { redirectTo: location.origin + "/" },
  });
  if (error) throw error;
}
export async function login(password) {
  localToken = (await api("login", { password })).access_token;
  sessionStorage.setItem("clientloop", localToken);
}
export async function logout() {
  try {
    if (localToken) await api("logout", {});
    if (supabase) await supabase.auth.signOut({ scope: "local" });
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
