## 2024-05-24 - Overly Permissive CORS Configuration
**Vulnerability:** Found a wildcard `allow_origins=["*"]` in the FastAPI application setup (`backend/app/main.py`), which exposes the application to Cross-Origin Resource Sharing (CORS) attacks by allowing any domain to send requests.
**Learning:** Hardcoded wildcard configurations are often used as temporary fixes during development but present significant security risks if pushed to production, as they bypass fundamental browser security controls.
**Prevention:** Always read allowed origins from environment variables (e.g., `ALLOWED_ORIGINS`) and configure them explicitly per environment to restrict access to trusted domains only.
