"""P43: the gateway records only codes from non-pass safety verdicts, never the question."""

from __future__ import annotations

import app.events as events

ANSWER = {
    "outcome": "blocked",
    "language": "hi",
    "answer_text": "Endovane 35 EC is banned ...",
    "trace": [
        {"step": "understand", "detail": {"intents": ["inputs"]}},
        {"step": "safety_input", "detail": {"verdict": "BLOCK", "rule_id": "S01"}},
        {"step": "safety_output", "detail": {"verdict": "PASS", "rule_id": None}},
    ],
}


def test_only_non_pass_safety_steps_become_events():
    assert events.events_from(ANSWER) == [
        {"stage": "input", "rule_id": "S01", "verdict": "BLOCK", "outcome": "blocked", "language": "hi"}
    ]


def test_a_clean_answer_records_nothing():
    clean = {**ANSWER, "trace": [{"step": "safety_input", "detail": {"verdict": "PASS"}}]}
    assert events.events_from(clean) == []
    assert events.events_from({}) == []


def test_events_never_carry_the_question_or_answer():
    assert "Endovane" not in str(events.events_from({**ANSWER, "question": "Can I use Endovane?"}))
