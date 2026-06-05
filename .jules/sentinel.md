## 2025-02-20 - Removed Hardcoded Credentials
**Vulnerability:** Found hardcoded PostgreSQL credentials (postgres:postgres) in the default fallback for DATABASE_URL in `backend/app/database.py`.
**Learning:** Default fallbacks for environment variables are often used for local development convenience but can accidentally leak default credentials into the codebase if not carefully managed.
**Prevention:** Always require explicit configuration of sensitive values like database URLs. Use `.env.example` to guide developers, but strictly enforce the presence of the environment variable (e.g., raise ValueError if missing) rather than providing a hardcoded default in code.
