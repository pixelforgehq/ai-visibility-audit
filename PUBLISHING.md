# Publishing to PyPI (maintainer checklist)

Nothing in this repo publishes itself. Publishing needs the maintainer's
own PyPI account — that is the only blocker; the package, build, and
upload workflow are ready.

## Recommended: Trusted Publishing (no token to store or leak)

1. Create an account at <https://pypi.org/account/register/> and verify
   the email address. Enable two-factor authentication (required).
   Do the same at <https://test.pypi.org/> if you want a dry run first
   (separate account database).
2. On PyPI: **Account settings → Publishing → Add a new pending
   publisher** with exactly:
   - PyPI project name: `ai-visibility-audit`
   - Owner: `pixelforgehq`
   - Repository name: `ai-visibility-audit`
   - Workflow name: `publish.yml`
   - Environment name: `pypi`
   (For TestPyPI, repeat there with environment name `testpypi`.)
   A *pending* publisher reserves the name for this repo before the
   first upload; it becomes a normal publisher after the first release.
3. Push this code to `pixelforgehq/ai-visibility-audit` (the workflow
   file must exist on the default branch).
4. Optional dry run: **Actions → Publish to PyPI → Run workflow** with
   target `testpypi`, then verify:
   `uvx --index https://test.pypi.org/simple/ ai-visibility-audit https://example.com`
5. Real release: create a GitHub Release (tag `v0.4.0`) — publishing the
   release triggers `.github/workflows/publish.yml`, which builds,
   twine-checks, and uploads via OIDC. No secret is stored in GitHub.
6. Verify: `uvx ai-visibility-audit https://example.com` and
   `uvx --from ai-visibility-audit ai-visibility-audit-mcp --help`.

Notes:

- A version number can never be re-uploaded to PyPI, even after deleting
  files. If 0.4.0 goes up broken, the fix ships as 0.4.1.
- Bump `version` in `pyproject.toml` **and** `__version__` in
  `src/ai_visibility_audit/__init__.py` together (a test enforces this),
  and add a `CHANGELOG.md` entry before tagging.

## Alternative: manual upload with an API token

```bash
python -m pip install build twine
python -m build
python -m twine check dist/*
python -m twine upload dist/*   # username: __token__, password: pypi-...
```

Create the token at <https://pypi.org/manage/account/token/> scoped to
this project after the first upload. Never commit the token or paste it
into chat/issues; prefer Trusted Publishing so no token exists at all.
