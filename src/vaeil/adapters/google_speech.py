"""Google Cloud speech for explicitly enabled, short interview turns."""

from base64 import b64decode, b64encode
from functools import cached_property
from threading import BoundedSemaphore

from google.auth import default
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from requests import RequestException


from vaeil.domain.interview import SpeechUnavailable


class GoogleInterviewSpeech:
    provider = "Google Cloud"
    consent = "yes"
    audio_type = "audio/mpeg"

    def __init__(self):
        self._capacity = BoundedSemaphore(2)

    @cached_property
    def _credentials(self):
        credentials, _ = default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        return credentials

    def _request(self, url, payload):
        if not self._capacity.acquire(blocking=False):
            raise SpeechUnavailable("Speech is busy.")
        try:
            with AuthorizedSession(self._credentials, refresh_timeout=5) as session:
                response = session.post(url, json=payload, timeout=(4, 15))
                response.raise_for_status()
                return response.json()
        except (GoogleAuthError, RequestException, ValueError):
            raise SpeechUnavailable("Google speech is unavailable.") from None
        finally:
            self._capacity.release()

    def synthesize(self, prompt: str) -> bytes:
        data = self._request("https://texttospeech.googleapis.com/v1/text:synthesize", {
            "input": {"text": prompt},
            "voice": {"languageCode": "en-US"},
            "audioConfig": {"audioEncoding": "MP3"},
        })
        try:
            audio = b64decode(data["audioContent"], validate=True)
        except (KeyError, TypeError, ValueError):
            raise SpeechUnavailable("Invalid audio response.") from None
        if not audio:
            raise SpeechUnavailable("Empty audio response.")
        return audio

    def transcribe(self, audio: bytes, encoding: str) -> str:
        data = self._request("https://speech.googleapis.com/v1/speech:recognize", {
            "config": {
                "encoding": encoding, "sampleRateHertz": 48000, "languageCode": "en-US",
                "enableAutomaticPunctuation": True,
            },
            "audio": {"content": b64encode(audio).decode("ascii")},
        })
        try:
            results = data.get("results", [])
            text = " ".join(
                result["alternatives"][0]["transcript"] for result in results if result.get("alternatives")
            ).strip()
        except (AttributeError, KeyError, IndexError, TypeError):
            raise SpeechUnavailable("Invalid transcription response.") from None
        if len(text) > 2000:
            raise SpeechUnavailable("Transcription is too long.")
        return text
