// Vercel builds talk directly to the API. Local builds use the Vite proxy.
const value = process.env.VITE_API_URL;
const url = URL.canParse(value) ? new URL(value) : null;
if (url?.protocol !== "https:" || url.origin !== value || url.hostname.includes("*")) {
  console.error("Set VITE_API_URL to the HTTPS API origin without a path or trailing slash.");
  process.exitCode = 1;
}
