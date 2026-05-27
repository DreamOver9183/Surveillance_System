## 2025-05-27 - Remove Hardcoded Database Credentials
**Vulnerability:** A hardcoded `DATABASE_URL` fallback string in `backend/app/database.py` contained plaintext credentials (`postgres:postgres`).
**Learning:** This could lead to accidental exposure of credentials if the code is deployed without setting environment variables or when committing code to a public repository.
**Prevention:** Strictly require the `DATABASE_URL` environment variable to be set, raising a `ValueError` if omitted. Avoid using fallback values containing credentials in production or version-controlled code.
