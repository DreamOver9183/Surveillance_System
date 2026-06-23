## 2024-03-24 - Hardcoded Database Credentials
**Vulnerability:** The database connection string fallback in `backend/app/database.py` contains hardcoded `postgres:postgres` credentials for the `DATABASE_URL`.
**Learning:** Hardcoded default credentials create a severe vulnerability where an attacker gaining source access immediately gains local database access. Even as a fallback, sensitive credentials should never be committed to source code as they can leak into public repositories or deployments.
**Prevention:** Always use environment variables for sensitive configuration and raise explicit errors (e.g., `ValueError`) when required security configurations are missing, rather than silently falling back to hardcoded insecure defaults.
