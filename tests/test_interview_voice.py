from fastapi.testclient import TestClient

from test_t6_application import app_for
from test_t7_application import setup
from test_t7_http import login
from vaeil.adapters.google_speech import SpeechUnavailable
from vaeil.adapters.persistence import open_repository
from vaeil.web import create_app


class SpeechFixture:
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
            failed = client.post("/api/me/interview/voice/prompt")
            assert failed.status_code == 503
            assert failed.json() == {"reason": "speech_unavailable"}
            assert client.post("/api/me/interview/answers", json={"answer": "Typed answer."}).status_code == 200
