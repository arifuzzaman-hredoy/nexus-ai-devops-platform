# Contributing to NEXUS AI

Thanks for taking a look. This is a portfolio/reference platform, but it is built
like a real service: small changes, green checks, honest documentation.

## Branch strategy

| Branch | Purpose |
| --- | --- |
| `main` | Always deployable; protected in a real setup |
| `develop` | Integration branch for the next release |
| `feature/<topic>` | One change per branch, branched from `develop` |
| `fix/<topic>` | Bug fixes |
| `docs/<topic>` | Documentation only |

Flow: `feature/*` → PR → `develop` → release PR → `main`. Tag releases `vX.Y.Z`.

## Local setup

```powershell
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv sync --extra dev --extra ml
uv run python -m ml.training.train --output-dir artifacts/models --tracking-uri file:./mlruns
pwsh -File scripts/dev.ps1 test
```

Linux/macOS: `make setup && make test`.

## Quality gates (must pass before a PR)

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy services/api/app automation/nexus_automation ml
uv run pytest
terraform -chdir=infra/terraform/envs/dev fmt -check -recursive
helm lint infra/helm/nexus-ai
(cd infra/ansible && ansible-lint)
```

CI runs the same set plus rendering and security scans.

## Commit messages

Conventional Commits, imperative mood, ≤72 character subject:

```
feat(api): add incident status transitions
fix(rag): handle chroma 1.x collection paths
docs(cost): record AWS estimate assumptions
chore(ci): bump trivy action
```

Reference issues (`Refs #12`) in the body, not the subject.

## Pull requests

- Keep the diff focused; do not mix refactors with features.
- Add or update tests for behaviour changes.
- Update the relevant `docs/*` file when status, architecture or cost changes.
- Paste the commands you ran and their results in the PR description.
- Never include `.env`, credentials, real AWS account IDs beyond the public demo
  one, or generated artifacts.

## Adding a dependency

1. Add it to `pyproject.toml` (and `requirements.txt` if the API image needs it).
2. Run `uv lock` and `uv sync`.
3. Confirm `trivy fs` reports no HIGH/CRITICAL with fixes available.
4. Note its purpose in `docs/TECHNOLOGY_MATRIX.md` if it is user-visible.

## Adding an API endpoint

- Put the route in `services/api/app/api/routes/`, a schema in `schemas/`, and
  business logic in `services/` if it is non-trivial.
- Mutations must depend on `require_api_key`.
- Add a test for success, validation failure and auth failure.
- Update the endpoint list in `README.md`.

## Security

Do not open a public issue for a vulnerability. Use GitHub private vulnerability
reporting or email the maintainer. See `docs/SECURITY_REPORT.md` for the current
threat model and known gaps.

## License

By contributing you agree that your contribution is licensed under MIT.
