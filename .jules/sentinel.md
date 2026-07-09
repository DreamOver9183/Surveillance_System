## 2025-05-16 - [Hardcoded Database Credentials]
**Vulnerability:** Found hardcoded database credentials (`postgresql+psycopg://postgres:postgres@localhost:5432/building_monitor`) in `backend/app/database.py` used as a fallback.
**Learning:** Fallback credentials in code can be accidentally deployed, leading to unauthorized access. The database configuration enforced the use of `DATABASE_URL` but previously had a dangerous fallback.
**Prevention:** Always raise an exception (like `ValueError`) if required sensitive environment variables like `DATABASE_URL` are not set. Never hardcode sensitive secrets in source code, even as fallbacks.
