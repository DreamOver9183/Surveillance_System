
## 2026-05-28 - Removed Hardcoded Database Credentials
**Vulnerability:** Hardcoded `postgresql+psycopg://...` credentials used as a fallback for the `DATABASE_URL` environment variable.
**Learning:** Fallbacks containing sensitive information (like usernames, passwords) present a significant security risk, especially in production environments where the codebase could be exposed.
**Prevention:** Explicitly require critical secrets to be supplied via environment variables, raising errors immediately at runtime if omitted rather than defaulting to insecure placeholders.
