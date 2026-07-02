## 2024-05-24 - Hardcoded Database Credentials in Config
**Vulnerability:** The `DATABASE_URL` fallback in `backend/app/database.py` contained hardcoded plaintext PostgreSQL credentials (`postgres:postgres`).
**Learning:** Default fallback values for critical configuration variables can inadvertently commit sensitive secrets into version control, posing a significant risk if the repository is exposed or shared.
**Prevention:** Always enforce the use of environment variables for secrets and credentials. Raise an explicit error (e.g., `ValueError`) during application startup if required sensitive configuration variables are missing.
