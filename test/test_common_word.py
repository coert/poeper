import io
import json
from types import TracebackType
from typing import override
from urllib.error import URLError
from urllib.request import Request

import pytest

from libs import common_word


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


def test_assess_common_dutch_word_returns_structured_verdict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests = []
    completion = {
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

    def respond(request: Request, timeout: float) -> FakeResponse:
        assert isinstance(request.data, bytes)
        requests.append(json.loads(request.data))
        return FakeResponse(json.dumps(completion).encode())

    monkeypatch.setattr(common_word, "urlopen", respond)

    assessment = common_word.assess_common_dutch_word("huis")

    assert assessment.common is True
    assert assessment.reason == "Het is een alledaags woord."
    assert assessment.warning is None
    assert assessment.is_name is False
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
    completion = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "common": True,
                            "is_name": False,
                            "reason": "Bekend Nederlands woord.",
                        }
                    )
                }
            }
        ]
    }

    def flaky(request: Request, timeout: float) -> FakeResponse:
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
        attempts["count"] += 1
        raise URLError("offline")

    monkeypatch.setattr(common_word, "urlopen", always_fails)

    assessment = common_word.assess_common_dutch_word("slof", retry_attempts=3)

    assert assessment.common is None
    assert assessment.warning is not None
    assert attempts["count"] == 3
