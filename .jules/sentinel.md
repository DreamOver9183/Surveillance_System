## 2024-06-22 - [Remove Hardcoded Secrets in DB Config]
**Vulnerability:** The backend `database.py` contained hardcoded PostgreSQL credentials (`postgres:postgres`) as a fallback for the `DATABASE_URL` environment variable.
**Learning:** Hardcoded credentials even in defaults can pose a critical security risk as they might be used in production or lead to privilege escalation if an attacker accesses the repository.
**Prevention:** Always enforce secrets or configuration to be loaded via environment variables or a secure secret manager. Fail loudly (e.g. `raise ValueError`) when required variables are not provided instead of supplying unsafe defaults.
