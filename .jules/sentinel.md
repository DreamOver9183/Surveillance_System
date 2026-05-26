## 2025-02-27 - Remove Hardcoded Database Credentials
**Vulnerability:** The default `DATABASE_URL` fallback in `backend/app/database.py` contained hardcoded `postgres:postgres` credentials for the local development database.
**Learning:** Hardcoding credentials, even for local development fallbacks, is a critical security vulnerability and can accidentally leak into staging or production environments.
**Prevention:** Always rely strictly on environment variables without hardcoded fallback credentials in source code. Use a fail-fast approach by raising exceptions when required environment variables are absent.
