from fastapi.testclient import TestClient

from test_t6_application import app_for
from test_t7_application import setup
from test_t7_http import login
from vaeil.domain.interview import SpeechUnavailable
from vaeil.adapters.persistence import open_repository
from vaeil.web import create_app


class SpeechFixture:
    provider = "Google Cloud"
    consent = "yes"
    audio_type = "audio/mpeg"

    def __init__(self):
        self.calls = []

    def synthesize(self, prompt):
        self.calls.append(("prompt", prompt))
        return b"fictional MP3"

    def transcribe(self, audio, encoding):
        self.calls.append(("recording", audio, encoding))
        return "I enjoy long walks."


def test_voice_prompt_omits_private_answer_and_transcription_requires_consent(tmp_path):
    speech = SpeechFixture()
    with open_repository("sqlite:///" + (tmp_path / "speech.sqlite").as_posix()) as repo:
        setup(repo)
        with TestClient(create_app(admission_application=app_for(repo), interview_speech=speech),
                        base_url="https://testserver", headers={"Origin": "https://testserver"}) as client:
            root = "/api/me/interview"
            prompt = root + "/voice/prompt"
            transcribe = root + "/voice/transcribe"
            assert client.post(prompt).status_code == 401
            login(client, "admin")
            assert client.post(prompt).status_code == 403
            login(client, "a")
            assert client.get(root).json()["voice_available"] is True
            assert client.post(root + "/answers", json={"answer": "My private answer."}).status_code == 200
            audio = client.post(prompt)
            assert audio.content == b"fictional MP3"
            assert audio.headers["content-type"] == "audio/mpeg"
            assert audio.headers["cache-control"] == "no-store"
            assert speech.calls == [("prompt", "What makes that experience important to you?")]
            webm = b"\x1a\x45\xdf\xa3fictional recording"
            assert client.post(transcribe, content=webm, headers={"Content-Type": "audio/webm"}).status_code == 400
            consent = {"Content-Type": "audio/webm", "X-Vaeil-Voice-Consent": "yes"}
            assert client.post(transcribe, content=webm, headers={**consent, "Origin": "https://other.invalid"}).status_code == 403
            assert client.post(transcribe, content=b"not audio", headers=consent).status_code == 400
            assert client.post(transcribe, content=webm * 50000, headers=consent).status_code == 413
            assert client.post(transcribe, content=webm, headers=consent).json() == {"transcript": "I enjoy long walks."}
            assert speech.calls[-1] == ("recording", webm, "WEBM_OPUS")
            assert [turn["answer"] for turn in client.get(root).json()["transcript"]] == ["My private answer."]


def test_provider_failure_keeps_interview_usable(tmp_path, monkeypatch):
    speech = SpeechFixture()

    def unavailable(prompt):
        raise SpeechUnavailable("provider details")

    monkeypatch.setattr(speech, "synthesize", unavailable)
    with open_repository("sqlite:///" + (tmp_path / "fallback.sqlite").as_posix()) as repo:
        setup(repo)
        with TestClient(create_app(admission_application=app_for(repo), interview_speech=speech),
                        base_url="https://testserver", headers={"Origin": "https://testserver"}) as client:
            login(client, "a")
            playback = client.post("/api/me/interview/voice/prompt")
            assert playback.status_code == 200
            assert playback.headers["x-vaeil-prompt-source"] == "bundled"
            assert playback.headers["content-type"] == "audio/mpeg"
            assert playback.content.startswith(b"ID3")
            assert client.post("/api/me/interview/answers", json={"answer": "Typed answer."}).status_code == 200

def test_configured_groq_voice_and_coaching_are_member_only(tmp_path, monkeypatch):
    from vaeil.adapters.groq_interview import GroqInterview

    monkeypatch.setenv("VAEIL_GROQ_INTERVIEW", "1")
    monkeypatch.setenv("GROQ_API_KEY", "fictional-token")
    monkeypatch.setattr(GroqInterview, "coach_fictional_example", lambda self: "Offer an easy way to decline.")
    with open_repository("sqlite:///" + (tmp_path / "coaching.sqlite").as_posix()) as repo:
        setup(repo)
        with TestClient(create_app(admission_application=app_for(repo)),
                        base_url="https://testserver", headers={"Origin": "https://testserver"}) as client:
            root = "/api/me/interview"
            coaching = root + "/coaching/example"
            assert client.post(coaching).status_code == 401
            login(client, "admin")
            assert client.post(coaching).status_code == 403
            login(client, "a")
            view = client.get(root).json()
            assert view["voice_provider"] == "Groq"
            assert view["voice_consent"] == "groq"
            assert "quiet walks" in view["coaching_example"]
            assert client.post(root + "/voice/transcribe", headers={"X-Vaeil-Voice-Consent": "yes"}).status_code == 400
            assert client.post(coaching, headers={"Origin": "https://other.invalid"}).status_code == 403
            result = client.post(coaching, json={"answer": "DO NOT SEND"})
            assert result.json() == {"suggestion": "Offer an easy way to decline."}
            assert result.headers["cache-control"] == "no-store"
            assert client.get(root).json()["transcript"] == []
