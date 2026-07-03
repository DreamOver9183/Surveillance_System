## 2024-07-03 - [Remove Hardcoded Database Credentials]
**Vulnerability:** The `DATABASE_URL` fallback in `backend/app/database.py` contained hardcoded credentials (`postgresql+psycopg://postgres:postgres@localhost:5432/building_monitor`).
**Learning:** Hardcoding credentials in source files, even as local defaults, poses a critical security risk. Such details can be accidentally exposed via source control or other means.
**Prevention:** Remove fallback defaults for sensitive credentials. Instead, enforce the requirement of environment variables (e.g., `os.getenv("DATABASE_URL")` with a `ValueError` if missing) and utilize external configuration management like `.env` files for local development.
