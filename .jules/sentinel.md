## 2024-05-20 - [Restrict CORS Origins]
**Vulnerability:** The FastAPI backend used a wildcard `allow_origins=["*"]` in its CORS configuration, which is a High Priority vulnerability that allows any domain to make cross-origin requests to the API.
**Learning:** This existed likely because of ease of development, where setting up specific allowed origins wasn't prioritized initially over getting the application to function locally.
**Prevention:** Always use a specific list of allowed origins, ideally controlled via environment variables (e.g., `ALLOWED_ORIGINS`), and configure local development hosts as defaults. Avoid using wildcard `["*"]` for CORS, especially when dealing with APIs that may handle sensitive data or actions.
