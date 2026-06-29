## 2026-06-29 - Remove hardcoded database credentials fallback
**Vulnerability:** Hardcoded PostgreSQL credentials in database.py fallback
**Learning:** Default fallbacks for critical secrets in code risk accidental exposure and undermine secure configuration practices.
**Prevention:** Use environment variables strictly and raise errors if missing.
