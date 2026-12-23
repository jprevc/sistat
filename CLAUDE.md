# sistat

## Agent skills

### Issue tracker

Issues and PRs live in the private Forgejo project `jprevc/sistat`, used through the `fj` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Uses the five triage labels: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. Only `ready-for-agent` starts a run. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one root `GLOSSARY.md` plus `docs/adr/`, both created when first needed. See `docs/agents/domain.md`.

### Checks

The checks CI runs (`.github/workflows/ci.yml`): `uv run ruff check . && uv run ruff format --check . && uv run mypy . && uv run pytest`. While iterating, run one test file: `uv run pytest tests/<file>.py`. Tests marked `live` hit the real API and are skipped unless asked for.

## Coding standards

Python code follows [CODING_STANDARDS.md](CODING_STANDARDS.md).
