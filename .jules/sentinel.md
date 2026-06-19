## 2024-06-19 - Hardcoded Database Credentials in Codebase
**Vulnerability:** Hardcoded PostgreSQL credentials were found as fallback in `backend/app/database.py`.
**Learning:** Hardcoded credentials even as fallbacks can easily be committed to version control, exposing them to attackers.
**Prevention:** Strictly require secrets to be loaded from environment variables and throw an error if they are missing to fail fast.
