"""Structured logs carry what happened, never what was asked."""

from __future__ import annotations

import json

from common import logs


def test_only_allowed_fields_are_written():
    line = logs.fields(
        "answer", request_id="r1", outcome="blocked", rule_id="S01",
        question="Can I use Endovane?", answer_text="Endovane is banned", name="Ramesh Patel",
    )
    assert line["event"] == "answer" and line["outcome"] == "blocked" and line["rule_id"] == "S01"
    assert "question" not in line and "answer_text" not in line and "name" not in line
    assert "Endovane" not in json.dumps(line)


def test_phone_numbers_are_masked_in_any_text():
    line = logs.fields("login_failed", user="+91 7000000001", reason="call 917000000036 now")
    assert "7000000001" not in json.dumps(line) and "917000000036" not in json.dumps(line)


def test_empty_values_are_dropped_and_lines_are_json(capsys):
    logs.setup("test")
    logs.log_event("request", request_id="r2", status=200, role=None, intents=[])
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert line["service"] == "test" and line["status"] == 200
    assert "role" not in line and "intents" not in line


def test_request_ids_are_never_masked():
    request_id = "a84c78a08dbd468ab82618f1300042b"
    assert logs.fields("request", request_id=request_id)["request_id"] == request_id
