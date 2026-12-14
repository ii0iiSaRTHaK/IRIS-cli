# IRIS
 
A small command-line coding agent built on the Gemini API. Run it in a project folder, give it a task, and it reads files, edits code, and runs commands to get it done.

[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/ii0iiSaRTHaK/gagent-cli/actions/workflows/tests.yml/badge.svg)](https://github.com/ii0iiSaRTHaK/gagent-cli/actions/workflows/tests.yml)

> Demo recording placeholder: record a short terminal walkthrough with [asciinema](https://asciinema.org/) or [VHS](https://github.com/charmbracelet/vhs).
 
```sh
iris "Add a /health endpoint to my Flask app"
```
 
## Features
 
- Tool loop built on Gemini function calling
- File tools: list, read, write, replace text, search
- Shell command tool with a timeout and confirmation for risky commands
- One-shot mode and interactive chat
- Configurable model (default: `gemini-3.1-flash-lite`)
- Local RAG retrieves relevant project code and curated coding references for each task
 
## Install
 
Requires Python 3.10+ and [uv](https://docs.astral.sh/uv/).
 
```sh
git clone https://github.com/ii0iiSaRTHaK/gagent-cli.git
cd gagent-cli
uv sync
```
 
To run it from any project folder, install it as a command:
 
```sh
uv tool install .
```
 
On first run, IRIS asks for your Gemini API key and saves it to a per-user `.env` file outside the project. You can also set `GEMINI_API_KEY` yourself.
 
## Usage
 
Run from the folder you want it to work on:
 
```sh
iris "Create hello.py that prints primes under 30 and run it"
iris                      # interactive chat
iris index                # build/update the local knowledge index
iris search "health route" # inspect relevant indexed sources
iris --model MODEL_NAME   # use a different model
iris --help
```
 
Inside a checkout without installing, use `uv run iris`.
 
Chat commands: `/help`, `/clear` (new conversation), `/exit`.
 
More examples are in [`examples/`](examples/).

## Project knowledge and RAG

IRIS incrementally indexes supported UTF-8 source and documentation files into `.iris/index.sqlite3`, then retrieves a few relevant chunks for each task. Run `iris index --rebuild` to rebuild the index or `iris search "query"` to preview matching sources and line numbers. `.iris/` is local and git-ignored. Curated notes in [`src/gagent/knowledge/`](src/gagent/knowledge/) summarize Gemini tool calling and embeddings, Python project quality, and frontend implementation, with links to official sources.

Retrieval uses Gemini embeddings (`GAGENT_EMBEDDING_MODEL`, default `gemini-embedding-001`), independent from the chat model. Indexing sends eligible source text to Google's Gemini API. IRIS skips common secret filenames, `.env*`, key and certificate files, symlinks, generated directories, and files over 300 KB; filtering is best-effort, so review your workspace before indexing. To include extra reference directories, set `GAGENT_KNOWLEDGE_DIRS` using the operating system's path separator.
 
## Configuration
 
| Setting | Flag | Default |
| --- | --- | --- |
| `GAGENT_MODEL` | `--model` | `gemini-3.1-flash-lite` |
| `GAGENT_MAX_STEPS` | `--max-steps` | `20` |
| `GAGENT_COMMAND_TIMEOUT` | `--timeout` | `30` (seconds, max 300) |
| `GAGENT_EMBEDDING_MODEL` | — | `gemini-embedding-001` |
| `GAGENT_KNOWLEDGE_DIRS` | — | — (additional reference directories) |
| none | `--yes` | off (auto-approves risky commands) |
 
The model must support function calling.
 
## How it works
 
```mermaid
flowchart LR
  U[Task in terminal] --> A[IRIS loop]
  A -->|Task plus retrieved context| G[Gemini API]
  G -->|Model turn and tool calls| A
  A --> T[Workspace tools]
  T -->|Function results| A
  T --> F[Project files and commands]
  A -->|Final answer| U
```

The Python loop calls `generate_content`, appends the returned model content unchanged, executes the function calls locally, appends matching function responses, and asks Gemini for the next turn. Automatic SDK function execution is disabled.
 
## Safety
 
- File access is limited to the current folder.
- Risky commands (such as `rm`, `git push`, `pip install`) ask for confirmation.
- Shell commands run with your user permissions, so review what it runs.
- Task text and any files the model reads are sent to the Gemini API.
- RAG adds snippets from indexed files to model context. Review eligible files before use; the local SQLite index is readable by your operating-system account.
- The command matcher is a convenience guardrail, not an OS sandbox; commands run with your user permissions.
 
## Development
 
```sh
uv sync --extra dev
uv run pytest
```
 
## License
 
MIT

## Limitations

- IRIS is a single-agent loop without persistent memory, diff preview, or automatic rollback.
- Command safety matching cannot recognize every dangerous command or shell alias.
- Text tools support UTF-8 files with size limits; Gemini model availability, quotas, and billing are managed by Google.

## Roadmap

- Optional diff preview and undo snapshots.
- More configurable command policies.
- Demo recording and release artifacts.

See [CONTRIBUTING.md](CONTRIBUTING.md). Suggested repository topics: `gemini`, `cli`, `ai-agent`, `python`, `developer-tools`.
 
