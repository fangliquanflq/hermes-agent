"""Regression for #122172: message identity and terminal evidence in Codex SSE assembly."""

from types import SimpleNamespace as NS

from agent.codex_runtime import _consume_codex_event_stream
from agent.codex_responses_adapter import _normalize_codex_response


def _message(item_id, text, phase=None):
    return NS(type="message", id=item_id, role="assistant", phase=phase, status="completed",
              content=[NS(type="output_text", text=text)])


def _added(item_id, phase, index):
    return NS(type="response.output_item.added", output_index=index,
              item=NS(type="message", id=item_id, phase=phase))


def _done(item, index):
    return NS(type="response.output_item.done", output_index=index, item=item)


def _terminal(output=None, event_type="response.completed", status=None):
    return NS(type=event_type, response=NS(output=output, status=status))


def test_interleaved_messages_retain_their_own_phase_and_complete_commentary():
    commentary, final = _message("a", "Complete commentary", None), _message("b", "Final answer", "final")
    spoken, reasoning, displayed = [], [], []
    events = [
        _added("a", "commentary", 0),
        NS(type="response.output_text.delta", item_id="a", delta="Short "),
        _added("b", "final", 1),
        NS(type="response.output_text.delta", item_id="b", delta="Final answer"),
        NS(type="response.output_text.delta", item_id="a", delta="commentary"),
        _done(final, 1), _done(commentary, 0),
        _terminal([_message("a", "Complete commentary", "commentary"), final]),
    ]
    response = _consume_codex_event_stream(events, model="codex", on_text_delta=spoken.append,
                                           on_reasoning_delta=reasoning.append,
                                           on_commentary_message=displayed.append)
    assert [item.id for item in response.output] == ["a", "b"]
    assert response.output[0].phase == "commentary"
    assert commentary.phase is None  # input frame not mutated
    assert spoken == ["Final answer"]
    assert displayed == ["Complete commentary"]
    assert response.output_text == "Final answer"
    message, finish = _normalize_codex_response(response, issuer_kind="codex_backend")
    assert (message.content, message.reasoning, finish) == ("Final answer", "Complete commentary", "stop")


def test_terminal_message_supplements_missing_done_and_bad_output_is_ignored():
    commentary = _message("a", "Checking", "commentary")
    final = _message("b", "Finished", "final")
    events = [_added("a", "commentary", 0), _done(commentary, 0),
              _added("b", "final", 1), _terminal([commentary, final])]
    response = _consume_codex_event_stream(events, model="codex")
    assert [item.id for item in response.output] == ["a", "b"]
    assert _normalize_codex_response(response, issuer_kind="codex_backend")[0].content == "Finished"
    for invalid in (None, "invalid", [], [None, {"type": "message", "content": "bad"}]):
        partial = _consume_codex_event_stream(events[:-1] + [_terminal(invalid)], model="codex")
        assert [item.id for item in partial.output] == ["a"]


def test_eof_preserves_partial_text_without_success_and_terminal_type_wins():
    events = [_added("a", "final", 0), _done(_message("a", "Partial", "final"), 0)]
    partial = _consume_codex_event_stream(events, model="codex")
    assert partial.status == "incomplete" and partial.output[0].content[0].text == "Partial"
    assert partial.incomplete_details.reason == "stream_eof"
    message, finish = _normalize_codex_response(partial, issuer_kind="codex_backend")
    assert (message.content, finish) == ("Partial", "incomplete")
    for kind, expected in (("response.incomplete", "incomplete"), ("response.failed", "failed")):
        result = _consume_codex_event_stream(events + [_terminal(event_type=kind)], model="codex")
        assert result.status == expected
