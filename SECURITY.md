# Security and evidence integrity

LIM is a research toolkit, not an access-control system or certification authority. It uses typed projections, SHA-256 receipts, bounded transport and deterministic comparisons to make observations reproducible.

- Do not use the collector against unreviewed sources, private records, credentials, or personal data.
- Use explicitly approved public source metadata; parsing never executes source content.
- Local index data, SQLite access, retention, backup, key management and authorization remain the operator's responsibility.
- Treat external model suggestions as unverified. They do not gain mapping or pipeline authority.
- Report security issues through a private GitHub security advisory if available. Do not publish secrets or exploitable details in an ordinary issue.
