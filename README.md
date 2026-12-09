# IRIS
 
A small command-line coding agent built on the Gemini API. Run it in a project folder, give it a task, and it reads files, edits code, and runs commands to get it done.
 
```sh
iris "Add a /health endpoint to my Flask app"
```
 
## Features
 
- Tool loop built on Gemini function calling
- File tools: list, read, write, replace text, search
- Shell command tool with a timeout and confirmation for risky commands
- One-shot mode and interactive chat
- Configurable model (default: `gemini-3.1-flash-lite`)
 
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
iris --model MODEL_NAME   # use a different model
iris --help
```
 
Inside a checkout without installing, use `uv run iris`.
 
Chat commands: `/help`, `/clear` (new conversation), `/exit`.
 
More examples are in [`examples/`](examples/).
 
## Configuration
 
| Setting | Flag | Default |
| --- | --- | --- |
| `GAGENT_MODEL` | `--model` | `gemini-3.1-flash-lite` |
| `GAGENT_MAX_STEPS` | `--max-steps` | `20` |
| `GAGENT_COMMAND_TIMEOUT` | `--timeout` | `30` (seconds, max 300) |
| none | `--yes` | off (auto-approves risky commands) |
 
The model must support function calling.
 
## How it works
 
IRIS sends your task and its tool list to Gemini, runs any tool calls the model returns, sends the results back, and repeats until the model gives a final answer or the step limit is reached.
 
## Safety
 
- File access is limited to the current folder.
- Risky commands (such as `rm`, `git push`, `pip install`) ask for confirmation.
- Shell commands run with your user permissions, so review what it runs.
- Task text and any files the model reads are sent to the Gemini API.
 
## Development
 
```sh
uv sync --extra dev
uv run pytest
```
 
## License
 
MIT
 
