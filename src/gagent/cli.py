"""Command-line interface for gagent."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from rich.console import Console
from rich.prompt import Confirm

from .agent import run_agent
from .config import get_api_key, has_saved_api_key, key_file_path
from .retrieval import format_context, index_workspace, retrieve

console = Console()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="iris", description="A Gemini coding agent for your terminal.")
    parser.add_argument("task", nargs="*", help="Task to complete; omit to enter interactive mode")
    parser.add_argument("--model", default=os.getenv("GAGENT_MODEL", "gemini-3.1-flash-lite"), help="Gemini model (default: GAGENT_MODEL or gemini-3.1-flash-lite)")
    parser.add_argument("--yes", action="store_true", help="Automatically approve commands flagged as destructive")
    parser.add_argument("--max-steps", type=int, default=int(os.getenv("GAGENT_MAX_STEPS", "20")), help="Maximum model turns (default: 20)")
    parser.add_argument("--timeout", type=int, default=int(os.getenv("GAGENT_COMMAND_TIMEOUT", "30")), help="Command timeout in seconds (default: 30)")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild the knowledge index when running `iris index`")
    return parser


def _print_help() -> None:
    console.print("""[bold cyan]IRIS terminal help[/bold cyan]

[bold]Start[/bold]
  uv run iris                     Open an interactive, context-preserving terminal chat.
  uv run iris \"task description\"  Run one coding task and exit.
  uv run iris index               Build/update the local RAG index.
  uv run iris search \"query\"     Search indexed code and reference docs.
  uv run iris help                Show this help without calling Gemini.

[bold]Chat commands[/bold]
  /help                           Show this command list.
  /clear                          Clear chat context and start a fresh conversation.
  /exit, /quit                    Leave IRIS.

[bold]Options[/bold]
  --model NAME                    Select a Gemini model (default: gemini-3.1-flash-lite).
  --max-steps N                   Limit model turns per message (default: 20).
  --timeout SECONDS               Limit each shell command (default: 30; max: 300).
  --yes                           Approve commands flagged as destructive.
  --rebuild                       Rebuild index when used with `iris index`.
  --help                          Show command-line options.

[bold]Coding tools IRIS can use[/bold]
  list_files, read_file, write_file, replace_in_file, search_in_files, search_knowledge, run_command

Destructive commands require confirmation unless --yes is set. File tools stay inside
the current project folder. Set GEMINI_API_KEY in the environment, or enter it on the
first run; IRIS stores it in your per-user config at:""")
    console.print(f"  {key_file_path()}")


def main() -> None:
    args = _parser().parse_args()
    if args.task and len(args.task) == 1 and args.task[0].lower() in {"help", "--help", "-h"}:
        _print_help()
        return
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key and not has_saved_api_key():
        if not sys.stdin.isatty():
            console.print(f"[red]No API key is configured.[/red] Run `uv run iris` in a terminal to enter it, or set GEMINI_API_KEY. Config path: {key_file_path()}")
            raise SystemExit(2)
        console.print(f"[dim]IRIS will save your key in a per-user .env file outside the project: {key_file_path()}[/dim]")
    api_key = get_api_key()
    if not api_key:
        console.print("[red]No API key entered. Set GEMINI_API_KEY or run IRIS again to retry setup.[/red]")
        raise SystemExit(2)
    if args.max_steps < 1:
        console.print("[red]--max-steps must be at least 1.[/red]")
        raise SystemExit(2)
    try:
        from google import genai
    except ImportError:
        console.print("[red]Gemini SDK missing. Install with: pip install -e '.[dev]'[/red]")
        raise SystemExit(2)
    client = genai.Client(api_key=api_key)
    if args.task and args.task[0].lower() == "index":
        try:
            stats = index_workspace(client, Path.cwd(), rebuild=args.rebuild,
                                    on_progress=lambda phase, done, total: console.print(f"[dim]Embedding {done}/{total} chunks...[/dim]"))
            console.print(f"[green]Indexed {stats['files']} files and {stats['chunks']} chunks ({stats['updated']} updated, {stats['removed']} removed).[/green]")
        except Exception as exc:
            console.print(f"[red]Indexing failed ({type(exc).__name__}): {exc}[/red]")
            raise SystemExit(1)
        return
    if args.task and args.task[0].lower() == "search":
        query = " ".join(args.task[1:]).strip()
        if not query:
            console.print("[red]Give a search query: uv run iris search \"query\"[/red]")
            raise SystemExit(2)
        try:
            index_workspace(client, Path.cwd())
            results = retrieve(client, Path.cwd(), query)
            console.print(format_context(results) or "No relevant indexed context found.")
        except Exception as exc:
            console.print(f"[red]Search failed ({type(exc).__name__}): {exc}[/red]")
            raise SystemExit(1)
        return
    if args.task:
        tasks = [" ".join(args.task)]
    else:
        console.print(f"[bold cyan]iris[/bold cyan]  [dim]{Path.cwd()} · {args.model}[/dim]")
        console.print("Hi, I'm IRIS. What would you like to work on? I'll keep the context as we chat. Type /exit to leave.\n")
        tasks = None
    conversation: list = []
    def confirm(command: str) -> bool:
        if args.yes:
            return True
        console.print(f"[yellow]This command needs approval:[/yellow] {command}")
        return Confirm.ask("Run it?", default=False)
    def on_tool(name: str, params: dict) -> None:
        # ASCII markers work in legacy Windows consoles using cp1252 as well as UTF-8 terminals.
        console.print(f"[bold blue]>> {name}[/bold blue] [dim]{params}[/dim]")
    while True:
        if tasks is not None:
            task = tasks.pop(0)
        else:
            try:
                task = console.input("[bold green]› [/bold green]").strip()
            except (EOFError, KeyboardInterrupt):
                console.print()
                break
            if task.lower() in {"/exit", "/quit"}:
                break
            if task.lower() == "/help":
                _print_help()
                continue
            if task.lower() == "/clear":
                conversation.clear()
                console.print("[dim]Conversation cleared. What would you like to do next?[/dim]")
                continue
            if not task:
                continue
        try:
            result = run_agent(client, task, model=args.model, max_steps=args.max_steps,
                               command_timeout=args.timeout, root=Path.cwd(), confirm=confirm, on_tool=on_tool,
                               on_index=lambda stats: console.print(f"[dim]RAG index: {stats['files']} files, {stats['chunks']} chunks[/dim]"),
                               on_rag_error=lambda message: console.print(f"[yellow]{message}[/yellow]"),
                               history=conversation if tasks is None else None)
            console.print(f"\n[bold cyan]IRIS:[/bold cyan] {result}\n")
        except KeyboardInterrupt:
            console.print("\n[yellow]Task interrupted.[/yellow]")
        except Exception as exc:
            console.print(f"[red]Agent error ({type(exc).__name__}): {exc}[/red]")
        if tasks is not None:
            break


if __name__ == "__main__":
    main()
