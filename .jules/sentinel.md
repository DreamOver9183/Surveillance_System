## 2024-05-24 - Removed Hardcoded Database Credentials
**Vulnerability:** A hardcoded PostgreSQL connection string (`postgresql+psycopg://postgres:postgres@localhost:5432/building_monitor`) was present as a fallback in `backend/app/database.py`.
**Learning:** Hardcoding sensitive credentials as fallbacks violates the fail-secure principle and presents a high risk of unauthorized database access, especially if code is inadvertently shared or pushed to version control.
**Prevention:** Always require credentials to be provided via environment variables (e.g., `DATABASE_URL`) and explicitly raise an error (like `ValueError`) on startup if they are missing. This ensures the application fails securely instead of running with compromised defaults.
