## 2025-02-19 - [Hardcoded Database Credentials]
**Vulnerability:** Hardcoded PostgreSQL credentials in `backend/app/database.py` used as a fallback for the `DATABASE_URL` environment variable.
**Learning:** Default fallback values for critical configuration variables (like database credentials) are dangerous as they can lead to accidental exposure or reliance on default credentials in unintended environments.
**Prevention:** Strictly enforce the presence of critical environment variables (e.g., using `os.getenv` and raising an exception if not set) instead of providing sensitive fallbacks.
