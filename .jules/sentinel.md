## 2024-06-08 - Overly Permissive CORS Configuration
**Vulnerability:** The backend FastAPI application was configured with `allow_origins=["*"]`, allowing any external domain to make requests to the API and read responses.
**Learning:** Hardcoding `["*"]` for CORS origins is a common development shortcut but creates significant security risks in production, especially for APIs handling sensitive data or authentication.
**Prevention:** Always use an environment variable (e.g., `ALLOWED_ORIGINS`) with safe, restrictive defaults to specify allowed CORS origins dynamically based on the environment (development, staging, production).
