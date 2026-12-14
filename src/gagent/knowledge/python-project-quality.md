# Python project and test guidance

Use the repository's existing package layout, style, and test commands before introducing a new framework. Keep tool functions small and deterministic so the agent can explain exactly which operation changed a file.

## Code changes

- Prefer a focused patch that follows nearby naming and formatting conventions.
- Validate external inputs at the boundary; keep filesystem resolution anchored to the project root.
- Make timeouts and size limits explicit for any operation that can block or consume unbounded resources.
- Return actionable errors, and avoid swallowing failures that should stop the task.
- Add tests for path escapes, malformed inputs, updates to existing files, and negative cases.

## Verification

- Inspect the repository's current test configuration before selecting a command.
- Run focused tests while iterating, then the full project suite before reporting completion.
- A test result is only evidence if the command actually ran and its exit code was checked.
- Keep generated caches, virtual environments, API keys, and local indexes out of version control.

## Sources

- [Python documentation](https://docs.python.org/3/)
- [pytest documentation](https://docs.pytest.org/en/stable/)
- [Packaging Python projects](https://packaging.python.org/en/latest/tutorials/packaging-projects/)
