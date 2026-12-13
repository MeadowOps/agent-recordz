# Releasing (for maintainers)

## First push

1. Create the GitHub repository, then commit and push this folder.
2. Open the **Actions** tab and confirm CI is green (Linux is first tested here).
3. Optional: set `NEXT_PUBLIC_REPO_URL` for the web player so its landing page links to the repository.

## Publish the `npx` command (npm)

The package name `agentrecordz` must be free on npm; check with `npm view agentrecordz`.

```bash
npm pack --dry-run          # check the file list (bin/, SDK source, LICENSE, README)
npm login
npm publish
```

After that `npx agentrecordz ...` works for everyone. Bump `version` in the root `package.json`
and `packages/sdk-python/pyproject.toml` together for each release. The launcher installs the
SDK from the files bundled in the npm package, so it needs no PyPI release.

## Publish to PyPI (optional, for `pip install agentrecordz`)

```bash
cd packages/sdk-python
python -m pip install build twine
python -m build
python -m twine upload dist/*
```

Then add `pip install "agentrecordz[playwright,mcp]"` to the README.

## Before every release

```bash
cd packages/sdk-python && ruff check agentrecordz tests examples ../../deployment && pytest
cd ../../apps/web-player && npm ci && npm run type-check && npm run lint && npm run build
```
