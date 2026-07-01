## 2024-07-01 - [Hardcoded Database Credentials]
**Vulnerability:** The `DATABASE_URL` fallback in `backend/app/database.py` contains hardcoded credentials (`postgresql+psycopg://postgres:postgres@localhost:5432/building_monitor`).
**Learning:** Hardcoded credentials even as fallbacks can expose sensitive systems if code is committed to public repositories or leaked.
**Prevention:** Remove fallback hardcoded credentials and enforce the presence of essential environment variables (e.g. raise a ValueError if missing), relying on `.env` or CI/CD secrets for configurations.
