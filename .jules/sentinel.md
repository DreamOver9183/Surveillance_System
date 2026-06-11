## 2024-05-18 - Hardcoded Database Credentials
**Vulnerability:** Found hardcoded database credentials (`postgres:postgres`) in the fallback `DATABASE_URL` within `backend/app/database.py`.
**Learning:** Hardcoded credentials in source code can easily be leaked through version control systems or unauthorized access to the codebase, compromising the database security.
**Prevention:** Always require sensitive configuration parameters like database URLs to be passed via environment variables or secure secret management systems. Do not provide default values that contain actual credentials in the code.
