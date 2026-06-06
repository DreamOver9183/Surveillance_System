## 2025-02-23 - Hardcoded Database Credentials
**Vulnerability:** Hardcoded fallback for `DATABASE_URL` including the username and password `postgres:postgres` in `backend/app/database.py`.
**Learning:** Hardcoding default credentials in fallback parameters can lead to unintended exposure or insecure default states if an environment variable is omitted.
**Prevention:** Remove fallback defaults for connection strings and fail securely (e.g. raise an error) if essential configurations are missing from the environment.
