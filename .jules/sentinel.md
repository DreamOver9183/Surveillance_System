
## 2026-07-13 - Hardcoded Database Credentials
**Vulnerability:** The application's database configuration (`backend/app/database.py`) contained a hardcoded fallback `DATABASE_URL` with default postgres credentials (`postgres:postgres`).
**Learning:** This is a critical security vulnerability that exposes database credentials and circumvents proper environment configuration, potentially allowing unauthorized database access if these defaults match deployed environments or are committed to public repositories.
**Prevention:** Never provide fallback defaults for sensitive configurations like database URLs, API keys, or secrets. Always mandate that these values be provided via environment variables, and fail fast (e.g., raise `ValueError`) if they are missing during application startup.
