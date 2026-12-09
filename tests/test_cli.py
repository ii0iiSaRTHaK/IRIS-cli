from types import SimpleNamespace

from google.genai import types

from gagent import cli


class FakeConsole:
    def __init__(self, inputs):
        self.inputs = iter(inputs)
        self.outputs = []

    def print(self, message=""):
        self.outputs.append(str(message))

    def input(self, _prompt):
        return next(self.inputs)


class FakeModels:
    def __init__(self):
        self.calls = []
        self.answers = iter(["Hi!", "Yes, I remember.", "Fresh conversation."])

    def generate_content(self, **kwargs):
        kwargs = {**kwargs, "contents": list(kwargs["contents"])}
        self.calls.append(kwargs)
        answer = next(self.answers)
        return SimpleNamespace(
            candidates=[SimpleNamespace(content=types.Content(role="model", parts=[types.Part.from_text(text=answer)]))],
            function_calls=None,
            text=answer,
        )


def test_interactive_chat_keeps_context_and_clear_resets_it(monkeypatch, tmp_path):
    from google import genai

    models = FakeModels()
    monkeypatch.setattr(genai, "Client", lambda api_key: SimpleNamespace(models=models))
    terminal = FakeConsole(["Hello", "Do you remember me?", "/clear", "Start over", "/exit"])
    monkeypatch.setattr(cli, "console", terminal)
    monkeypatch.setattr("sys.argv", ["iris"])
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    monkeypatch.chdir(tmp_path)

    cli.main()

    assert len(models.calls) == 3
    assert len(models.calls[0]["contents"]) == 1
    assert len(models.calls[1]["contents"]) == 3
    assert models.calls[1]["contents"][0].parts[0].text == "Hello"
    assert models.calls[1]["contents"][1].parts[0].text == "Hi!"
    assert len(models.calls[2]["contents"]) == 1
    rendered = "\n".join(terminal.outputs)
    assert "Hi, I'm IRIS" in rendered
    assert "IRIS:[/bold cyan] Hi!" in rendered
    assert "Conversation cleared" in rendered
