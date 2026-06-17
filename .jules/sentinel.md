
## 2026-06-17 - [Hardcoded Database Credentials]
**Vulnerability:** Hardcoded PostgreSQL credentials (`postgres:postgres`) discovered as a fallback in `DATABASE_URL` within `backend/app/database.py`.
**Learning:** Developers sometimes leave local development credentials as fallbacks for convenience, exposing them to the repository.
**Prevention:** Remove fallback hardcoded credentials for database URLs and raise an explicit error (e.g. `ValueError`) if required environment variables are missing.
