## 2024-06-03 - Hardcoded Database Credentials
**Vulnerability:** The database URL was hardcoded with `postgres:postgres` credentials in `backend/app/database.py` as a fallback.
**Learning:** Hardcoded credentials even as fallbacks can easily be deployed to production by accident or exposed in public repositories.
**Prevention:** Always require sensitive credentials to be passed via environment variables and fail loudly (`raise ValueError`) if they are missing.

## 2024-06-03 - Overly Permissive CORS
**Vulnerability:** `allow_origins=["*"]` was used in `backend/app/main.py` allowing any domain to interact with the API.
**Learning:** Wildcard CORS allows malicious sites to perform CSRF-like attacks via AJAX if credentials/cookies are involved or simply leak sensitive data to unauthorized domains.
**Prevention:** Use an environment variable to allow specific trusted origins (like `http://localhost:3000,http://localhost:8000`) and parse it into a list.