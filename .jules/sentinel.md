## 2026-06-07 - Overly Permissive CORS Configuration
**Vulnerability:** The backend FastAPI application configured `CORSMiddleware` with `allow_origins=["*"]`.
**Learning:** Using a wildcard for allowed origins exposes the API to Cross-Origin requests from any domain, bypassing the Same-Origin Policy. This can lead to CSRF-like attacks or unintended data exposure to malicious sites, which is an especially big issue if authentication relies on cookies or if internal endpoints are exposed.
**Prevention:** Use the `ALLOWED_ORIGINS` environment variable to define an explicit allowlist of trusted domains, defaulting to trusted internal domains like `http://localhost:3000` and `http://localhost:8000`.
