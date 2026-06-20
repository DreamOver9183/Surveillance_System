## 2026-06-20 - [Hardcoded Database Credentials]
**Vulnerability:** A hardcoded PostgreSQL connection string containing credentials (`postgres:postgres`) was found in `backend/app/database.py` as a fallback value for the `DATABASE_URL` environment variable.
**Learning:** Even default or local development credentials should not be hardcoded in the source code as they might end up being used in production if the environment variable is misconfigured or missing, potentially leading to unauthorized database access.
**Prevention:** Strictly require the `DATABASE_URL` environment variable to be set, and raise an error (e.g., `ValueError`) if it is not provided, rather than falling back to hardcoded strings.
