from pathlib import Path

from gagent.config import get_api_key, has_saved_api_key


def test_first_run_prompts_and_saves_key_outside_project(tmp_path: Path):
    env_file = tmp_path / "user-config" / ".env"
    prompts = []

    def fake_prompt(message: str) -> str:
        prompts.append(message)
        return "test-key-value"

    assert get_api_key(key_file=env_file, prompt=fake_prompt) == "test-key-value"
    assert len(prompts) == 1
    assert "input hidden" in prompts[0]
    assert env_file.read_text(encoding="utf-8") == "GEMINI_API_KEY=test-key-value\n"
    assert has_saved_api_key(env_file)
    assert get_api_key(key_file=env_file, prompt=lambda _: "unexpected") == "test-key-value"


def test_environment_key_takes_precedence_over_config(tmp_path: Path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("GEMINI_API_KEY=stored-key\n", encoding="utf-8")
    monkeypatch.setenv("GEMINI_API_KEY", "environment-key")
    assert get_api_key(key_file=env_file, prompt=lambda _: "unexpected") == "environment-key"


def test_empty_first_run_key_is_not_saved(tmp_path: Path):
    env_file = tmp_path / "iris" / ".env"
    assert get_api_key(key_file=env_file, prompt=lambda _: "  ") is None
    assert not env_file.exists()
