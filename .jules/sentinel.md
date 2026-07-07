## 2026-07-07 - [Remove Hardcoded Database Credentials]
**Vulnerability:** The application had hardcoded database credentials (`postgres:postgres`) configured as a default fallback for `DATABASE_URL` in `backend/app/database.py`.
**Learning:** Hardcoded default credentials present a risk if deployed or committed inadvertently, bypassing external environment-based configuration management.
**Prevention:** Always enforce the explicit provision of environment variables for sensitive connections like `DATABASE_URL` and fail securely during initialization if they are missing.
