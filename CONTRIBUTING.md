# Contributing to AgentRecordz

## Setup

```bash
# Fork the repository, clone your fork, then from its root:
pip install -e "packages/sdk-python[mcp,playwright,dev]"
playwright install chromium
```

## Checks (the same ones CI runs)

```bash
cd packages/sdk-python
ruff check agentrecordz tests examples ../../deployment
pytest

cd ../../apps/web-player
npm ci
npm run type-check
npm run lint
npm run build
```

## Pull requests

1. Fork the repository and create a branch.
2. Make your change, with tests.
3. Run the checks above.
4. Open a pull request against `main`.

Keep SDK dependencies small (`pydantic`, `pillow`, `click`; Playwright stays optional).
If you change `schema.py`, update `apps/web-player/src/lib/types.ts` and `ARCHITECTURE.md`.
The skill text lives in `packages/sdk-python/agentrecordz/assets/SKILL.md`; the copies under `deployment/` must stay identical to it (a test checks this).
The README pictures in `docs/images/` are generated images; replace them as PNG/GIF files if the interface changes.
There are two players, the one embedded in `cli.py` and the web player, so check both.
