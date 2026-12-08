"""Opt-in live Gemini smoke test using only generated synthetic content."""
import array
import io
import os
import sys
import time
import wave

import pytest

from modules import gemini_services, voice_chat


LIVE_TEST_ENABLED = os.environ.get("MINDMITRA_RUN_LIVE_GEMINI_TESTS") == "1"


def _wav_to_16khz_mono_pcm(audio_data):
    with wave.open(io.BytesIO(audio_data), "rb") as wav_file:
        channels = wav_file.getnchannels()
        sample_width = wav_file.getsampwidth()
        sample_rate = wav_file.getframerate()
        frames = wav_file.readframes(wav_file.getnframes())
    if channels != 1 or sample_width != 2 or sample_rate <= 0:
        raise AssertionError("Live TTS returned an unsupported WAV format.")

    samples = array.array("h")
    samples.frombytes(frames)
    if sys.byteorder != "little":
        samples.byteswap()
    target_count = round(len(samples) * 16000 / sample_rate)
    if not samples or target_count <= 0:
        raise AssertionError("Live TTS returned no audio frames.")
    converted = array.array(
        "h",
        (
            samples[min(int(index * sample_rate / 16000), len(samples) - 1)]
            for index in range(target_count)
        ),
    )
    if sys.byteorder != "little":
        converted.byteswap()
    return converted.tobytes()


@pytest.mark.skipif(
    not LIVE_TEST_ENABLED,
    reason="Set MINDMITRA_RUN_LIVE_GEMINI_TESTS=1 after provider and privacy approval.",
)
def test_live_gemini_chat_english_telugu_tts_and_transcription(record_property):
    config = voice_chat.configuration()
    service = gemini_services.GeminiServices(config)
    context = {
        "track": "adult",
        "score": 10,
        "level": 2,
        "crisis": 0,
        "lang": "en",
    }

    started = time.perf_counter()
    reply = service.generate_reply(
        context,
        "en",
        [],
        "For this synthetic integration check, reply with the exact marker MINDMITRA_LIVE_OK.",
        voice_chat.SYSTEM_PROMPTS,
    )
    record_property("chat_latency_seconds", round(time.perf_counter() - started, 3))
    assert "MINDMITRA_LIVE_OK" in reply

    for language, phrase in (
        ("en", "This is a synthetic MindMitra speech integration test."),
        ("te", "ఇది మైండ్‌మిత్రా కోసం సింథటిక్ పరీక్ష మాట."),
    ):
        started = time.perf_counter()
        audio = service.synthesize_audio(language, phrase)
        record_property(f"{language}_tts_latency_seconds", round(time.perf_counter() - started, 3))
        with wave.open(io.BytesIO(audio), "rb") as wav_file:
            assert wav_file.getnframes() > 0
        pcm = _wav_to_16khz_mono_pcm(audio)
        started = time.perf_counter()
        transcript = service.transcribe_pcm(pcm)
        record_property(f"{language}_stt_latency_seconds", round(time.perf_counter() - started, 3))
        assert transcript.strip()
