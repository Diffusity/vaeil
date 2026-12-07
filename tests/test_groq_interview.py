import httpx

from vaeil.domain.interview import SpeechUnavailable
from vaeil.adapters.groq_interview import GroqInterview

import pytest


def test_groq_speech_and_coaching_use_documented_endpoints(monkeypatch):
    requests = []
    wav = b"RIFF\x00\x00\x00\x00WAVEtest"

    def post(url, **kwargs):
        requests.append((url.rsplit("/", 1)[-1], kwargs))
        if url.endswith("/speech"):
            return httpx.Response(200, content=wav, request=httpx.Request("POST", url))
        if url.endswith("/transcriptions"):
            return httpx.Response(200, json={"text": " I enjoy walking. "}, request=httpx.Request("POST", url))
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "Try suggesting a time and place."}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", post)
    groq = GroqInterview("fictional-token")
    assert groq.synthesize("What do you enjoy?") == wav
    assert groq.transcribe(b"fixture", "WEBM_OPUS") == "I enjoy walking."
    assert groq.coach_fictional_example() == "Try suggesting a time and place."
    assert [name for name, _ in requests] == ["speech", "transcriptions", "completions"]
    assert requests[1][1]["files"]["file"] == ("recording.webm", b"fixture", "audio/webm")
    assert requests[2][1]["headers"] == {"Authorization": "Bearer fictional-token"}
    assert "fictional" in requests[2][1]["json"]["messages"][1]["content"].lower()


def test_groq_errors_are_reported_without_provider_details(monkeypatch):
    def post(url, **kwargs):
        return httpx.Response(429, text="provider details", request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(SpeechUnavailable, match="Groq interview service is unavailable"):
        GroqInterview("fictional-token").synthesize("A prompt")
