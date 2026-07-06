## 2024-07-06 - [Hardcoded Database Credentials]
**Vulnerability:** Hardcoded PostgreSQL credentials in `backend/app/database.py` fallback.
**Learning:** Fallback defaults for environment variables shouldn't contain sensitive credentials, as they get committed to version control and can expose sensitive infrastructure.
**Prevention:** Raise an exception if the required environment variable is not set, enforcing secure configuration at deployment time.
