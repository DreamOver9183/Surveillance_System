## 2025-03-09 - Hardcoded Database Credentials
**Vulnerability:** Hardcoded PostgreSQL connection string containing username and password in `backend/app/database.py` used as a fallback for the `DATABASE_URL` environment variable.
**Learning:** Hardcoded credentials even as fallbacks can be leaked through source control and pose a critical security risk. The application must fail securely if required configuration is missing.
**Prevention:** Explicitly enforce that all sensitive configuration values (like database URLs, API keys) are provided via environment variables, and raise descriptive exceptions (e.g., `ValueError`) during startup if they are missing. Do not provide sensitive default fallbacks in source code.
