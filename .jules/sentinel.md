## 2024-06-09 - [Remove Hardcoded Database Credentials in Fallback]
**Vulnerability:** A hardcoded fallback database URL containing credentials (`postgres:postgres`) was found in `backend/app/database.py`.
**Learning:** Hardcoding credentials, even as fallbacks for environment variables, is a critical security risk. It can expose sensitive information in source code repositories. Applications should rely strictly on environment variables or secure credential managers for sensitive data.
**Prevention:** Always require environment variables for database URLs and credentials. Do not provide default fallbacks that contain secrets. Raise an error if the required environment variables are missing during initialization to fail fast and securely.
