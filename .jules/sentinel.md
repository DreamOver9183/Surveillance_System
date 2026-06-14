## 2025-02-14 - Remove Hardcoded Database Credentials
**Vulnerability:** Hardcoded database connection string including username and password (`postgres:postgres`) in `backend/app/database.py` fallback configuration.
**Learning:** Default database fallback values with credentials can easily end up hardcoded in production if the environment variables are not correctly configured. Relying on hardcoded default passwords is a critical security vulnerability that could be exposed if the code is accessed.
**Prevention:** Always rely strictly on environment variables for sensitive configuration like database credentials. If an expected secret is missing, the application should fail securely (e.g., raise a `ValueError`) during startup rather than using an insecure fallback.
