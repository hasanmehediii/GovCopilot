import pytest
from pydantic import SecretStr

from scripts.phase1_smoke import provider_environment, validate_isolated_database
from services.common.config import get_settings


def test_local_smoke_clears_hosted_credentials():
    assert provider_environment("ollama") == {"ANSWER_PROVIDER": "ollama", "GROQ_API_KEY": ""}


def test_hosted_smoke_requires_separate_evaluation_credentials(monkeypatch):
    get_settings().groq_api_key = SecretStr("synthetic-application-key")
    monkeypatch.delenv("EVAL_GROQ_API_KEY", raising=False)
    with pytest.raises(ValueError):
        provider_environment("groq")
    monkeypatch.setenv("EVAL_GROQ_API_KEY", "synthetic-application-key")
    with pytest.raises(ValueError):
        provider_environment("groq")
    monkeypatch.setenv("EVAL_GROQ_API_KEY", "synthetic-evaluation-key")
    assert provider_environment("groq")["GROQ_API_KEY"] == "synthetic-evaluation-key"


def test_smoke_rejects_application_database_even_if_it_is_sqlite(tmp_path):
    path = tmp_path / "application.db"
    path.touch()
    get_settings().database_url = "sqlite:///" + path.as_posix()
    with pytest.raises(ValueError, match="application database"):
        validate_isolated_database(get_settings().database_url)


def test_windows_cleanup_targets_only_the_owned_process_tree(monkeypatch):
    from unittest.mock import Mock

    import scripts.phase1_smoke as smoke

    process = Mock(pid=123)
    process.poll.return_value = None
    run = Mock()
    monkeypatch.setattr(smoke.subprocess, "run", run)
    monkeypatch.setattr(smoke.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    smoke.stop_process(process, windows=True)
    assert run.call_args.args[0] == ["taskkill.exe", "/PID", "123", "/T", "/F"]
    process.terminate.assert_not_called()
    process.wait.assert_called_once_with(timeout=10)
