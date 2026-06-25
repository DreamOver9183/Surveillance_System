## 2025-02-27 - [Hardcoded Database Credentials Fallback]
**Vulnerability:** The backend configuration in `backend/app/database.py` used a hardcoded PostgreSQL connection string (`postgresql+psycopg://postgres:postgres@localhost:5432/building_monitor`) as a fallback if `DATABASE_URL` was not provided in the environment.
**Learning:** Providing fallback credentials for local development creates a critical security risk as these secrets can accidentally be deployed or exposed if the environment is misconfigured.
**Prevention:** Always fail securely by raising an error (e.g., `ValueError`) when required security-related environment variables are missing, forcing explicit configuration in all environments.
