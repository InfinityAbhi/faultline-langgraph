# Deployment boundaries

This repository has not undergone an external security review. Keep model
credentials in environment variables or a secret manager. Do not commit
`.env`, raw production inputs, browser traces, or checkpoint databases.
Run dependencies from the committed lockfile and review dependency updates.

Report a vulnerability privately through the repository security advisory
feature if enabled; do not include credentials or private user data in an issue.

See `docs/operations.md` for component-specific limits and deployment controls.
