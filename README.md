# gagent

**A small Gemini coding agent that reads, edits, and runs code in your current project.**

[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/ii0iiSaRTHaK/gagent-cli/actions/workflows/tests.yml/badge.svg)](https://github.com/ii0iiSaRTHaK/gagent-cli/actions/workflows/tests.yml)

> Demo recording placeholder: add an asciinema or VHS recording here after publishing the repository.

## Features

- Gemini function calling with an explicit, inspectable tool loop.
- Workspace-scoped file listing, reading, writing, literal replacement, and search.
- Project-local shell commands with timeouts, bounded output, and confirmation for risky operations.
- Interactive sessions, configurable model, and a small Python package with tests.

## Install

Python 3.10 or newer and [uv](https://docs.astral.sh/uv/) are required. From this checkout, sync the environment once:

```sh
uv sync
```

On the first `uv run iris` launch, IRIS asks for your Gemini API key with hidden input and saves it in a per-user `.env` outside the project folder. You can instead set the environment variable yourself:

```sh
# macOS/Linux
export GEMINI_API_KEY="your-key"
# Windows PowerShell
$env:GEMINI_API_KEY = "your-key"
```

Install with `uv sync --extra dev` to run the tests.

## Quickstart

Run IRIS from the terminal in the project directory it should work on. From this checkout, `uv run` installs/synchronizes the project environment and starts the CLI directly; no editor or code runner is involved.

```sh
uv run iris "Add a /health endpoint to my Flask app"
uv run iris "Create hello.py that prints primes under 30 and run it"
uv run iris                     # interactive mode; /exit quits
uv run iris help                # list flags, chat commands, and coding tools
uv run iris --model gemini-2.5-flash "Explain this project"
```

The installed `gagent` command remains available as an alias.

With no task argument, IRIS opens a chat in the current terminal. It greets you, answers each prompt, and carries the conversation forward so follow-up requests can refer to earlier messages. Type `/exit` to close the session; start `uv run iris` again for a fresh conversation.

Inside the chat, `/help` lists commands and tools, `/clear` starts a fresh conversation, and `/exit` or `/quit` closes IRIS. `uv run iris --help` shows command-line flags.

Interactive example:

```text
› Add a health route to the Flask app and run its tests.
→ list_files {'path': '.', 'pattern': '*.py'}
→ read_file {'path': 'app.py'}
→ replace_in_file {'path': 'app.py', ...}
→ run_command {'command': 'python -m pytest'}
✓ Added the endpoint; tests pass.
› /exit
```

More sample sessions are in [`examples/`](examples/).

## How it works

```mermaid
flowchart LR
  U[Task in terminal] --> A[gagent loop]
  A -->|Generate content with tool declarations| G[Gemini API]
  G -->|Model content and function calls| A
  A --> T[Workspace tools]
  T -->|Function response parts| A
  T --> F[Files and commands in current project]
  A -->|Final answer| U
```

The Python loop calls `generate_content`, appends the returned model content unchanged, executes any returned function calls, appends function responses, and requests the next model turn. Automatic SDK function execution is disabled.

## Safety model

- File paths are resolved under the current working directory. Parent traversal and symlinks that resolve outside it are rejected. File reads and writes are capped at 200 KB.
- File listing and search skip common generated/dependency directories; command execution runs with the workspace as its working directory.
- Commands matching common destructive patterns (including `rm`, `git push`, and `pip install`) require interactive confirmation. `--yes` approves those prompts automatically; use it only when you intend that behavior.
- Commands have a configurable timeout (default 30 seconds, capped at 300) and output is truncated. This is a convenience guardrail, not an operating-system sandbox: shell commands run with your user permissions and can access other files or the network. Review commands and use an OS/container sandbox for untrusted tasks.
- Gemini receives task text and any file contents you ask it to inspect. Do not use it with secrets you cannot share with your configured model provider.

## Configuration

| Setting | CLI option | Default | Meaning |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | — | first-run setup | Key from the environment, or entered on first run and saved to the per-user `iris/.env` config file (outside the project) |
| `GAGENT_MODEL` | `--model` | `gemini-3.1-flash-lite` | Model name; the CLI option takes precedence |
| `GAGENT_MAX_STEPS` | `--max-steps` | `20` | Maximum model turns for one task |
| `GAGENT_COMMAND_TIMEOUT` | `--timeout` | `30` seconds | Per-command timeout, capped at 300 seconds |
| — | `--yes` | off | Approve commands flagged as destructive |

To swap models, set `GAGENT_MODEL` or pass `--model MODEL_NAME`. The selected model must support function calling in the Gemini API.

## Limitations

- This is a single-agent loop with no persistent memory, diff preview, or automatic rollback.
- The command safety matcher is intentionally small and cannot recognize every dangerous command or shell alias.
- Text file tools support UTF-8 files only; large files have size limits.
- API availability, quotas, billing, and model capabilities are controlled by Google.

## Roadmap

- Optional diff preview and undo snapshots.
- More robust command policy configuration.
- Demo recording and published release artifacts.

## Development

```sh
python -m pip install -e ".[dev]"
pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Repository description: **A Gemini-powered coding agent for your terminal.** Suggested topics: `gemini`, `cli`, `ai-agent`, `python`, `developer-tools`.
