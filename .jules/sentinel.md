## 2024-06-26 - Hardcoded Database Credentials Fallback
**Vulnerability:** A hardcoded PostgreSQL database URL containing plaintext credentials (`postgres:postgres`) was used as a fallback for the `DATABASE_URL` environment variable.
**Learning:** Even default or local development credentials should not be hardcoded as fallbacks, as they can inadvertently end up in production or be scraped from source control, providing an easy entry point.
**Prevention:** Strictly enforce that configuration containing secrets (like database URLs) must be provided via environment variables, and raise an explicit error (e.g., `ValueError`) when they are missing.
