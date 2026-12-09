# Contributing

Thanks for helping improve gagent. Open an issue for a larger change, then submit a focused pull request.

## Development

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest
```

Keep workspace file access inside the sandbox, return expected tool failures as text, and add tests for behavior changes. Use conventional commit subjects such as `feat: add diff preview` or `fix: reject symlink escapes`. Never add API keys or project secrets.
