import io
import json
from collections.abc import Iterator
from types import TracebackType
from typing import override
from urllib.error import URLError
from urllib.request import Request

import pytest

from libs import common_word

MODELS_PAYLOAD = {"data": [{"id": "discovered-model"}]}


class FakeResponse(io.BytesIO):
    @override
    def __enter__(self) -> FakeResponse:
        return self

    @override
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()


@pytest.fixture(autouse=True)
def reset_discovered_model() -> Iterator[None]:
    common_word._discovered_model = None
    yield
    common_word._discovered_model = None


def completion_payload() -> dict[str, object]:
    return {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "common": True,
                            "is_name": False,
                            "reason": "Het is een alledaags woord.",
                        }
                    )
                }
            }
        ]
    }


def test_assess_common_dutch_word_returns_structured_verdict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests = []
    completion = completion_payload()

    def respond(request: Request, timeout: float) -> FakeResponse:
        if request.get_method() == "GET":
            return FakeResponse(json.dumps(MODELS_PAYLOAD).encode())
        assert isinstance(request.data, bytes)
        requests.append(json.loads(request.data))
        return FakeResponse(json.dumps(completion).encode())

    monkeypatch.setattr(common_word, "urlopen", respond)

    assessment = common_word.assess_common_dutch_word("huis")

    assert assessment.common is True
    assert assessment.reason == "Het is een alledaags woord."
    assert assessment.warning is None
    assert assessment.is_name is False
    assert requests[0]["model"] == "discovered-model"
    system_prompt = requests[0]["messages"][0]["content"]
    assert "MARS, SPAR" in system_prompt
    assert "MESS, EIJS, EINS" in system_prompt
    assert "DAGE, FINE" in system_prompt
    assert "LARS, NINA" in system_prompt


def test_name_is_never_accepted_as_common(monkeypatch: pytest.MonkeyPatch) -> None:
    completion = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "common": True,
                            "is_name": True,
                            "reason": "Het is een Nederlandse voornaam.",
                        }
                    )
                }
            }
        ]
    }

    def respond(request: Request, timeout: float) -> FakeResponse:
        if request.get_method() == "GET":
            return FakeResponse(json.dumps(MODELS_PAYLOAD).encode())
        return FakeResponse(json.dumps(completion).encode())

    monkeypatch.setattr(common_word, "urlopen", respond)

    assessment = common_word.assess_common_dutch_word("tijn")

    assert assessment.common is False
    assert assessment.is_name is True


def test_assess_common_dutch_word_warns_and_allows_on_connection_error(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def fail(request: Request, timeout: float) -> None:
        raise URLError("offline")

    monkeypatch.setattr(common_word, "urlopen", fail)

    assessment = common_word.assess_common_dutch_word("huis")

    assert assessment.common is None
    assert assessment.warning is not None
    assert "zonder controle ingepland" in caplog.text


def test_assess_retries_on_transient_errors_then_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = {"count": 0}
    completion = completion_payload()

    def flaky(request: Request, timeout: float) -> FakeResponse:
        if request.get_method() == "GET":
            return FakeResponse(json.dumps(MODELS_PAYLOAD).encode())
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise URLError("temporary")
        return FakeResponse(json.dumps(completion).encode())

    monkeypatch.setattr(common_word, "urlopen", flaky)

    assessment = common_word.assess_common_dutch_word("slof", retry_attempts=3)

    assert assessment.common is True
    assert assessment.warning is None
    assert attempts["count"] == 3


def test_assess_warns_after_retry_exhaustion(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts = {"count": 0}

    def always_fails(request: Request, timeout: float) -> None:
        if request.get_method() == "POST":
            attempts["count"] += 1
        raise URLError("offline")

    monkeypatch.setattr(common_word, "urlopen", always_fails)

    assessment = common_word.assess_common_dutch_word("slof", retry_attempts=3)

    assert assessment.common is None
    assert assessment.warning is not None
    assert attempts["count"] == 3


def test_model_discovery_uses_first_endpoint_model_and_caches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    discovery_calls = {"count": 0}
    completion = completion_payload()

    def respond(request: Request, timeout: float) -> FakeResponse:
        if request.get_method() == "GET":
            discovery_calls["count"] += 1
            return FakeResponse(json.dumps(MODELS_PAYLOAD).encode())
        return FakeResponse(json.dumps(completion).encode())

    monkeypatch.setattr(common_word, "urlopen", respond)

    common_word.assess_common_dutch_word("huis")
    common_word.assess_common_dutch_word("kas")

    assert discovery_calls["count"] == 1
    assert common_word._discovered_model == "discovered-model"


def test_env_override_wins_over_discovery(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POEPER_VLLM_MODEL", "env-model")
    discovery_calls = {"count": 0}
    completion = completion_payload()

    def respond(request: Request, timeout: float) -> FakeResponse:
        if request.get_method() == "GET":
            discovery_calls["count"] += 1
            return FakeResponse(json.dumps(MODELS_PAYLOAD).encode())
        assert isinstance(request.data, bytes)
        payload = json.loads(request.data)
        assert payload["model"] == "env-model"
        return FakeResponse(json.dumps(completion).encode())

    monkeypatch.setattr(common_word, "urlopen", respond)

    assessment = common_word.assess_common_dutch_word("huis")

    assert assessment.common is True
    assert discovery_calls["count"] == 0


def test_explicit_model_argument_wins_over_discovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    discovery_calls = {"count": 0}
    completion = completion_payload()

    def respond(request: Request, timeout: float) -> FakeResponse:
        if request.get_method() == "GET":
            discovery_calls["count"] += 1
            return FakeResponse(json.dumps(MODELS_PAYLOAD).encode())
        assert isinstance(request.data, bytes)
        payload = json.loads(request.data)
        assert payload["model"] == "explicit-model"
        return FakeResponse(json.dumps(completion).encode())

    monkeypatch.setattr(common_word, "urlopen", respond)

    assessment = common_word.assess_common_dutch_word("huis", model="explicit-model")

    assert assessment.common is True
    assert discovery_calls["count"] == 0


def test_falls_back_to_default_model_when_discovery_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    completion = completion_payload()

    def respond(request: Request, timeout: float) -> FakeResponse:
        if request.get_method() == "GET":
            raise URLError("geen models-endpoint")
        assert isinstance(request.data, bytes)
        payload = json.loads(request.data)
        assert payload["model"] == common_word.FALLBACK_VLLM_MODEL
        return FakeResponse(json.dumps(completion).encode())

    monkeypatch.setattr(common_word, "urlopen", respond)

    assessment = common_word.assess_common_dutch_word("huis")

    assert assessment.common is True
    assert assessment.warning is None
