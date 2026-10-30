# Project overlay: verify (`dev-process-kit`)

Canonical verification commands for `dev-process-kit` itself:

## Static checks

```bash
ruff check .
mypy
```

## Tests

```bash
python -m pytest tests -q
```

## Process checks

```bash
python scripts/check_sdd_docs.py validate
python scripts/check_sdd_docs.py status
```
