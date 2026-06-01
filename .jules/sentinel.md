## 2024-06-01 - Overly Permissive CORS Configuration
**Vulnerability:** The backend FastAPI application configured `CORSMiddleware` with `allow_origins=["*"]`, permitting any origin to access the API.
**Learning:** Overly permissive CORS can expose the API to cross-origin attacks and allow unauthorized sites to interact with the backend, potentially compromising user data.
**Prevention:** Use specific origins for the `allow_origins` parameter. A list of trusted origins should be passed instead of a wildcard, configurable via environment variables (e.g., `ALLOWED_ORIGINS`).
