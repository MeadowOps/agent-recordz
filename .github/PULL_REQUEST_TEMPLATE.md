## What does this PR do?

<!-- One or two sentences. -->

## Related issue

Closes #

## Checklist

- [ ] `ruff check agentrecordz tests examples ../../deployment` passes (from `packages/sdk-python/`)
- [ ] `pytest` passes
- [ ] If `schema.py` changed: `apps/web-player/src/lib/types.ts` and `ARCHITECTURE.md` updated
- [ ] If the skill text changed: copies under `deployment/` are identical (the test checks this)
- [ ] `npm run type-check && npm run lint && npm run build` passes (from `apps/web-player/`)
- [ ] README updated if behaviour changed
