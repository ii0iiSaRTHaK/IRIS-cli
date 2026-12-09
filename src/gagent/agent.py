"""Manual Gemini function-calling loop."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from google.genai import types

from . import tools as workspace_tools

FUNCTIONS = [
    {"name": "list_files", "description": "List workspace files, optionally filtered by glob.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING", "description": "Workspace-relative directory, default ."}, "pattern": {"type": "STRING", "description": "Filename or relative path glob, default *"}}}},
    {"name": "read_file", "description": "Read a UTF-8 text file in the workspace.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Create or overwrite a UTF-8 text file in the workspace.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "content": {"type": "STRING"}}, "required": ["path", "content"]}},
    {"name": "replace_in_file", "description": "Replace the first matching literal substring, or all occurrences when all=true.", "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}, "find": {"type": "STRING"}, "replace": {"type": "STRING"}, "all": {"type": "BOOLEAN"}}, "required": ["path", "find", "replace"]}},
    {"name": "search_in_files", "description": "Case-insensitive literal search in workspace text files.", "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}, "path": {"type": "STRING"}, "pattern": {"type": "STRING"}}, "required": ["query"]}},
    {"name": "run_command", "description": "Run a shell command in the project workspace. Destructive commands require user confirmation.", "parameters": {"type": "OBJECT", "properties": {"command": {"type": "STRING"}, "timeout": {"type": "INTEGER", "description": "Timeout in seconds, at most 300."}}, "required": ["command"]}},
]


def execute_tool(name: str, args: dict[str, Any], root: Path,
                 confirm: Callable[[str], bool] | None = None) -> str:
    try:
        if name == "list_files": return workspace_tools.list_files(root, args.get("path", "."), args.get("pattern", "*"))
        if name == "read_file": return workspace_tools.read_file(root, args["path"])
        if name == "write_file": return workspace_tools.write_file(root, args["path"], args["content"])
        if name == "replace_in_file": return workspace_tools.replace_in_file(root, args["path"], args["find"], args["replace"], args.get("all", False))
        if name == "search_in_files": return workspace_tools.search_in_files(root, args["query"], args.get("path", "."), args.get("pattern", "*"))
        if name == "run_command": return workspace_tools.run_command(root, args["command"], args.get("timeout", 30), confirm)
        return f"Tool error: unknown tool {name!r}"
    except Exception as exc:
        return f"Tool error ({type(exc).__name__}): {exc}"


def run_agent(client: Any, task: str, *, model: str = "gemini-3.1-flash-lite", root: Path | None = None,
              max_steps: int = 20, command_timeout: int = 30, confirm: Callable[[str], bool] | None = None,
              on_tool: Callable[[str, dict[str, Any]], None] | None = None,
              on_result: Callable[[str], None] | None = None,
              history: list[Any] | None = None) -> str:
    """Run one turn, optionally continuing an interactive session's history."""
    workspace = (root or Path.cwd()).resolve()
    if history is None:
        history = []
    history.append(types.Content(role="user", parts=[types.Part.from_text(text=task)]))
    config = types.GenerateContentConfig(
        tools=[types.Tool(function_declarations=[types.FunctionDeclaration(**fn) for fn in FUNCTIONS])],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        system_instruction=("You are IRIS, a friendly conversational coding assistant working in the user's current project. "
                            "Chat naturally, remember the conversation, and use the available tools when asked to inspect or change code. "
                            "Be clear about what you did and never claim a command or test succeeded unless its tool result confirms it."),
        temperature=0.2,
    )
    for _ in range(max_steps):
        response = client.models.generate_content(model=model, contents=history, config=config)
        if response.candidates and response.candidates[0].content:
            model_content = response.candidates[0].content
            history.append(model_content)
        else:
            model_content = None
        calls = list(response.function_calls or [])
        if not calls:
            answer = response.text or "The model returned no text."
            if on_result: on_result(answer)
            return answer
        result_parts = []
        for call in calls:
            name = call.name or ""
            args = dict(call.args or {})
            if name == "run_command":
                args["timeout"] = min(args.get("timeout", command_timeout), command_timeout)
            if on_tool: on_tool(name, args)
            output = execute_tool(name, args, workspace, confirm)
            result_parts.append(types.Part.from_function_response(name=name, response={"result": output}))
        history.append(types.Content(role="user", parts=result_parts))
    raise RuntimeError(f"Reached the maximum of {max_steps} model steps. Increase --max-steps to continue.")
