## 2024-05-30 - Remove hardcoded default database credentials
**Vulnerability:** A hardcoded connection string with default credentials (`postgres:postgres`) was used as a fallback for the database configuration.
**Learning:** Default fallback configurations in code can be mistakenly deployed or committed, allowing unauthorized database access if these configurations use weak/default credentials.
**Prevention:** Strictly enforce the presence of essential configurations via environment variables and raise an immediate failure (e.g., ValueError) when omitted, preventing accidental reliance on unsafe defaults.
