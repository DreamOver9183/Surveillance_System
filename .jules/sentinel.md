## 2026-07-05 - Remove Hardcoded Database Credentials
**Vulnerability:** Hardcoded fallback database connection string including plaintext credentials (`postgres:postgres`) found in `backend/app/database.py`.
**Learning:** Default fallback strings often silently obscure configuration errors and can easily leak standard credentials into source control, creating a critical vulnerability.
**Prevention:** Use environment variables for all sensitive configuration and force the application to fail early (e.g., raise `ValueError`) if critical configuration like `DATABASE_URL` is missing.
