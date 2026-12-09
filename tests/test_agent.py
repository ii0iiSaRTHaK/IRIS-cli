from pathlib import Path
from types import SimpleNamespace

from google.genai import types

from gagent.agent import run_agent


class FakeModels:
    def __init__(self):
        self.calls = []
        self.first_content = types.Content(role="model", parts=[types.Part.from_function_call(name="write_file", args={"path": "hello.py", "content": "print('hello')\n"})])
        self.replies = [
            SimpleNamespace(
                candidates=[SimpleNamespace(content=self.first_content)],
                function_calls=[SimpleNamespace(name="write_file", args={"path": "hello.py", "content": "print('hello')\n"})], text=None,
            ),
            SimpleNamespace(
                candidates=[SimpleNamespace(content=types.Content(role="model", parts=[types.Part.from_text(text="Created hello.py and verified it.")]))],
                function_calls=None, text="Created hello.py and verified it.",
            ),
            SimpleNamespace(
                candidates=[SimpleNamespace(content=types.Content(role="model", parts=[types.Part.from_text(text="hello.py prints hello.")]))],
                function_calls=None, text="hello.py prints hello.",
            ),
        ]

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        return self.replies.pop(0)


def test_manual_function_loop_retains_model_turns_and_returns_tool_results(tmp_path: Path):
    models = FakeModels()
    client = SimpleNamespace(models=models)
    conversation = []
    answer = run_agent(client, "create hello.py", root=tmp_path, history=conversation)
    assert answer == "Created hello.py and verified it."
    assert (tmp_path / "hello.py").read_text() == "print('hello')\n"
    first_history = models.calls[0]["contents"]
    second_history = models.calls[1]["contents"]
    assert second_history[1] is models.first_content
    assert second_history[2].role == "user"
    assert "Wrote hello.py" in second_history[2].parts[0].function_response.response["result"]
    assert first_history[0].parts[0].text == "create hello.py"
    followup = run_agent(client, "What does it print?", root=tmp_path, history=conversation)
    assert followup == "hello.py prints hello."
    third_history = models.calls[2]["contents"]
    assert third_history is conversation
    assert third_history[-2].parts[0].text == "What does it print?"
    assert third_history[-3].parts[0].text == "Created hello.py and verified it."


def test_tool_errors_are_returned_to_model(tmp_path: Path):
    models = FakeModels()
    models.replies[0].function_calls[0].args = {"path": "../escape", "content": "bad"}
    models.replies[0].candidates[0].content.parts[0].function_call.args = {"path": "../escape", "content": "bad"}
    run_agent(SimpleNamespace(models=models), "try write", root=tmp_path)
    result = models.calls[1]["contents"][2].parts[0].function_response.response["result"]
    assert "Tool error" in result and "escapes workspace" in result
