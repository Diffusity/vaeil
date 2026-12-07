"""Groq voice practice and coaching for a fixed fictional example."""

from logging import getLogger
from threading import BoundedSemaphore

import httpx

from vaeil.domain.interview import FICTIONAL_COACHING_EXAMPLE, SpeechUnavailable


logger = getLogger(__name__)


class GroqInterview:
    provider = "Groq"
    consent = "groq"
    audio_type = "audio/wav"

    def __init__(self, api_key: str):
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._capacity = BoundedSemaphore(2)

    def _request(self, path, **payload):
        if not self._capacity.acquire(blocking=False):
            raise SpeechUnavailable("Interview practice is busy.")
        try:
            response = httpx.post(
                f"https://api.groq.com/openai/v1/{path}",
                headers=self._headers, timeout=httpx.Timeout(15, connect=4), **payload,
            )
            response.raise_for_status()
            return response
        except httpx.HTTPStatusError as error:
            logger.warning("Groq %s returned HTTP %s", path, error.response.status_code)
            raise SpeechUnavailable("Groq interview service is unavailable.") from None
        except httpx.HTTPError:
            logger.warning("Groq %s could not be reached", path)
            raise SpeechUnavailable("Groq interview service is unavailable.") from None
        finally:
            self._capacity.release()

    def synthesize(self, prompt: str) -> bytes:
        response = self._request("audio/speech", json={
            "model": "canopylabs/orpheus-v1-english", "voice": "hannah",
            "input": prompt, "response_format": "wav",
        })
        audio = response.content
        if not audio.startswith(b"RIFF") or audio[8:12] != b"WAVE":
            logger.warning("Groq audio/speech returned data without a WAV header")
            raise SpeechUnavailable("Invalid audio response.")
        return audio

    def transcribe(self, audio: bytes, encoding: str) -> str:
        extension = {"WEBM_OPUS": "webm", "OGG_OPUS": "ogg"}[encoding]
        response = self._request("audio/transcriptions", data={
            "model": "whisper-large-v3-turbo", "language": "en", "response_format": "json",
        }, files={"file": (f"recording.{extension}", audio, f"audio/{extension}")})
        try:
            text = response.json()["text"].strip()
        except (ValueError, KeyError, AttributeError, TypeError):
            raise SpeechUnavailable("Invalid transcription response.") from None
        if len(text) > 2000:
            raise SpeechUnavailable("Transcription is too long.")
        return text

    def coach_fictional_example(self) -> str:
        response = self._request("chat/completions", json={
            "model": "openai/gpt-oss-20b", "reasoning_effort": "low", "max_completion_tokens": 500,
            "messages": [
                {"role": "system", "content": (
                    "You are a dating conversation coach. Offer one brief, practical suggestion "
                    "and a respectful example message that leaves room to decline. "
                    "Write plain text in no more than 70 words."
                )},
                {"role": "user", "content": f"Fictional practice example: {FICTIONAL_COACHING_EXAMPLE}"},
            ],
        })
        try:
            text = response.json()["choices"][0]["message"]["content"].strip()
        except (ValueError, KeyError, IndexError, AttributeError, TypeError):
            raise SpeechUnavailable("Invalid coaching response.") from None
        if not 1 <= len(text) <= 1000:
            raise SpeechUnavailable("Invalid coaching response.")
        return text
