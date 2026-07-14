
## 2026-07-14 - [Hardcoded Database Secret Fallback]
**Vulnerability:** A hardcoded PostgreSQL connection string was used as a fallback for the `DATABASE_URL` environment variable in `backend/app/database.py`.
**Learning:** Relying on hardcoded credentials as fallbacks can easily lead to accidental commits of sensitive information and expose databases to unauthorized access.
**Prevention:** Ensure required credentials are provided exclusively via environment variables and enforce this strictly by raising an error (e.g., `ValueError`) during application startup if they are missing.
