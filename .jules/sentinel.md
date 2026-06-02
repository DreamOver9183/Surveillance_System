## 2024-05-18 - Hardcoded Database Credentials

**Vulnerability:** The backend `database.py` file contained a hardcoded default `DATABASE_URL` with embedded credentials (`postgres:postgres@localhost`).
**Learning:** Hardcoding credentials as fallbacks, even for local development, risks exposing sensitive information if the code is made public or if production environments fail to set the environment variable and inadvertently use the local fallback.
**Prevention:** Remove hardcoded credentials from the codebase entirely. Require explicit configuration via environment variables (e.g., `DATABASE_URL`), and fail-fast with a clear error message if the required configuration is missing. For local testing, developers can supply a secure local alternative (like `sqlite:///:memory:`).
