# ClientLoop web

Use Node 22.12 or later. Run npm ci, then npm run dev with the FastAPI service on port 8000. Open http://127.0.0.1:5173. Vite proxies /api locally. For a hosted frontend, set VITE_API_URL to the public API origin without a trailing slash. Never use VITE_ variables for credentials.

Each feature has its own directory under src/features. The application shell handles auth, navigation and concurrent workspace loading. The record hook fetches details and polls active jobs. The comparison displays the backend's original result, including measured timing, evidence and source links. A history fallback is needed for deep links.

Run npm test and npm run build. See ../../docs/testing.md for the local browser workflow.
