"""Voice fallback coverage for terminal turns without streamed text."""

from queue import Queue
from types import SimpleNamespace

from tui_gateway import server


def _turn(*, streamed: bool):
    return SimpleNamespace(tts_queue=Queue(), tts_text_streamed=streamed)


def test_budget_exhausted_final_text_uses_live_tts_queue(monkeypatch):
    monkeypatch.setenv("HERMES_VOICE_TTS", "1")
    turn = _turn(streamed=False)

    server._after_complete_turn(
        "sid", {"session_key": "", "pending_title": None}, turn,
        "I ran out of steps; here is what I found.",
    )

    assert turn.tts_queue.get_nowait() == "I ran out of steps; here is what I found."


def test_streamed_final_text_is_not_queued_twice(monkeypatch):
    monkeypatch.setenv("HERMES_VOICE_TTS", "1")
    turn = _turn(streamed=True)

    server._after_complete_turn(
        "sid", {"session_key": "", "pending_title": None}, turn, "Already spoken.",
    )

    assert turn.tts_queue.empty()