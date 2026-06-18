## 2025-02-14 - [CORS Middleware Misconfiguration]
**Vulnerability:** The FastAPI backend hardcoded `allow_origins=["*"]` in `CORSMiddleware`, ignoring the `ALLOWED_ORIGINS` environment variable. This overly permissive setting is an open security vulnerability allowing any origin to access the API.
**Learning:** Defaulting to wildcard origins in production systems exposes the backend to Cross-Site Request Forgery (CSRF) and unwanted access by malicious actors across domains.
**Prevention:** Always restrict `allow_origins` to specific, trusted domains using an environment variable like `ALLOWED_ORIGINS` to maintain environmental control without compromising security. Default to an empty list or a strict subset if unspecified.
