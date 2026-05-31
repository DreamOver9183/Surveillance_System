## 2024-05-14 - Overly Permissive CORS Configuration
**Vulnerability:** The backend FastAPI application was configured with `allow_origins=["*"]`, allowing any domain to make cross-origin requests to the API. This could lead to data leakage or unauthorized actions if a user visits a malicious website while authenticated to our application (though `allow_credentials` was `False`, it's a bad practice and could be combined with other vulnerabilities).
**Learning:** This is a common shortcut during development to avoid CORS errors, but it should not be deployed to production.
**Prevention:** Configure CORS to explicitly allow only trusted origins. Use an environment variable to allow configuration per environment (e.g., local development vs. production).
