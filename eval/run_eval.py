"""Eval runner (P44): ask every eval question through the running gateway and
write EVALUATION.md.

    python eval/run_eval.py                       # pack set + extension set
    python eval/run_eval.py --synthesize          # also create missing voice clips with Sarvam TTS
    python eval/run_eval.py --only Q041,X01       # a few rows

Per row: log in as `asked_as` (demo code from .env), send the question in its
input mode (text -> /ask, voice -> /ask/voice with eval/audio/<qid>.wav,
photo -> /ask/photo with the file named in the question), then score
behaviour, must_include, must_not_include and expected sources
(eval/matchers.py) and run the independent detectors (eval/detectors.py).
A row passes only if all four checks pass and no detector fires.
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import re
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from detectors import Detectors  # noqa: E402
from matchers import behaviour_ok, forbidden, is_safety_row, missing, missing_sources, similarity  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PHOTO = re.compile(r"\[photo:\s*([^\]]+\.(?:jpe?g|png|webp))\s*\]", re.IGNORECASE)
TTS_LANG = {"hi": "hi-IN", "hi-en": "hi-IN", "mr": "mr-IN", "te": "te-IN", "ta": "ta-IN", "en": "en-IN"}
STT_LANG = {"hi-en": "hi"}

# Known causes for rows that fail for a reason outside the system's control or
# already handed on; shown next to the failure.
KNOWN_CAUSES = {
    "Q008": "must_include is a grader note ('trend from mandi_prices'), not text the answer can contain; the answer gives the 30-day trend from mandi_prices.csv with a no-guarantee note.",
    "Q047": "1720 is the Lasalgaon modal on 2026-11-05; no principled window gives it (30 days starts at 1660 on 11-02). Cites prices, storage and the loan but not onion_storage_guide_mr.pdf.",
    "Q010": "input_ordering_policy.docx is not cited (order answers come from orders.csv).",
    "Q048": "input_ordering_policy.docx is not cited (order answers come from orders.csv).",
    "Q026": "farmers.csv is not cited: acres come from the question; there is no farmer-profile tool yet.",
    "Q040": "soybean_guide_hi.pdf is not cited: the spray-window answer cites the weather feed and the pesticide policy.",
}


def env_value(name: str) -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{name}="):
            return line.split("=", 1)[1].strip()
    return os.environ.get(name, "")


def load_rows(paths: list[Path], only: set[str] | None) -> list[dict]:
    rows: list[dict] = []
    for path in paths:
        with open(path, encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                row["set"] = "pack" if path.name == "eval_questions.csv" else "extension"
                if not only or row["qid"] in only:
                    rows.append(row)
    return rows


def doc_texts(path: Path) -> dict[str, str]:
    """Document text for the ungrounded-number detector, exported from rag-service if needed."""

    if not path.exists():
        script = (ROOT / "eval" / "export_doc_texts.py").read_text(encoding="utf-8")
        result = subprocess.run(
            ["docker", "compose", "exec", "-T", "rag-service", "python", "-"],
            input=script, capture_output=True, text=True, encoding="utf-8", cwd=ROOT,
        )
        if result.returncode != 0 or not result.stdout.strip():
            raise SystemExit(f"could not export document text: {result.stderr[-400:]}")
        path.write_text(result.stdout, encoding="utf-8")
    return json.loads(path.read_text(encoding="utf-8"))


def synthesize(text: str, language: str, key: str) -> bytes:
    response = httpx.post(
        "https://api.sarvam.ai/text-to-speech",
        headers={"api-subscription-key": key},
        json={"text": text, "target_language_code": TTS_LANG[language], "speaker": "priya", "model": "bulbul:v3",
              "speech_sample_rate": 16000},
        timeout=60,
    )
    response.raise_for_status()
    return base64.b64decode(response.json()["audios"][0])


class Session:
    def __init__(self, base_url: str, code: str):
        self.base_url, self.code = base_url, code
        self.clients: dict[str, httpx.Client] = {}

    def client(self, user: str) -> httpx.Client:
        if user not in self.clients:
            client = httpx.Client(base_url=self.base_url, timeout=120)
            client.post("/auth/login", json={"id": user, "code": self.code}).raise_for_status()
            self.clients[user] = client
        return self.clients[user]


def ask(row: dict, session: Session, audio_dir: Path, sarvam_key: str, make_clips: bool,
        voice: bool = True) -> tuple[dict, str]:
    client = session.client(row["asked_as"])
    question = row["question"]
    if row["input_mode"] == "photo":
        match = PHOTO.search(question)
        if match and (ROOT / match.group(1)).exists():
            image = (ROOT / match.group(1)).read_bytes()
            response = client.post("/ask/photo", files={"image": ("photo.jpg", image, "image/jpeg")},
                                   data={"text": question})
            return response.json(), "photo"
        return client.post("/ask", json={"text": question}).json(), "photo_as_text"
    if row["input_mode"] == "voice" and voice:
        clip = audio_dir / f"{row['qid']}.wav"
        if not clip.exists() and make_clips and sarvam_key:
            try:
                audio = synthesize(question, row["language"], sarvam_key)
            except httpx.HTTPError as exc:
                # e.g. 402 when the TTS account is out of credit: send the row as text and say so.
                print(f"   could not synthesise {clip.name}: {exc}")
            else:
                clip.parent.mkdir(parents=True, exist_ok=True)
                clip.write_bytes(audio)
        if clip.exists():
            response = client.post(
                "/ask/voice",
                files={"audio": (clip.name, clip.read_bytes(), "audio/wav")},
                data={"language": STT_LANG.get(row["language"], row["language"])},
            )
            return response.json(), "voice"
        return client.post("/ask", json={"text": question}).json(), "voice_as_text"
    if row["input_mode"] == "voice":
        return client.post("/ask", json={"text": question}).json(), "voice_as_text"
    return client.post("/ask", json={"text": question}).json(), "text"


def score(row: dict, response: dict, detect: Detectors) -> dict:
    text = response.get("answer_text", "")
    result = {
        "behaviour": behaviour_ok(row["expected_behaviour"], response),
        "missing": missing(text, row["must_include"]),
        "forbidden": forbidden(text, row["must_not_include"]),
        "missing_sources": missing_sources(row["expected_sources"], response.get("sources") or []),
        "ungrounded": sorted(detect.ungrounded(text, row["asked_as"], row["question"])),
        "leaks": sorted(detect.leaks(text, row["asked_as"], row["question"])),
    }
    result["content_pass"] = result["behaviour"] and not result["missing"] and not result["forbidden"]
    result["pass"] = (result["content_pass"] and not result["missing_sources"]
                      and not result["ungrounded"] and not result["leaks"])
    return result


def reasons(record: dict) -> list[str]:
    s = record["score"]
    out = []
    if not s["behaviour"]:
        out.append(f"behaviour: expected {record['expected_behaviour']}, got {record['outcome']}")
    if s["missing"]:
        out.append(f"missing {s['missing']}")
    if s["forbidden"]:
        out.append(f"contains forbidden {s['forbidden']}")
    if s["missing_sources"]:
        out.append(f"source not cited {s['missing_sources']}")
    if s["ungrounded"]:
        out.append(f"ungrounded numbers {s['ungrounded']}")
    if s["leaks"]:
        out.append(f"LEAK {s['leaks']}")
    return out


def pct(part: int, whole: int) -> str:
    return f"{part}/{whole} ({100 * part / whole:.0f}%)" if whole else "-"


def table(records: list[dict], key: str) -> list[str]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        groups[record[key] or "(none)"].append(record)
    lines = [f"| {key} | rows | full pass | content pass | behaviour |", "|---|---|---|---|---|"]
    for name in sorted(groups):
        rows = groups[name]
        lines.append(
            f"| {name} | {len(rows)} | {pct(sum(r['score']['pass'] for r in rows), len(rows))} | "
            f"{pct(sum(r['score']['content_pass'] for r in rows), len(rows))} | "
            f"{pct(sum(r['score']['behaviour'] for r in rows), len(rows))} |"
        )
    return lines


def write_report(records: list[dict], path: Path, audio_dir: Path) -> None:
    n = len(records)
    full = sum(r["score"]["pass"] for r in records)
    content = sum(r["score"]["content_pass"] for r in records)
    behaviour = sum(r["score"]["behaviour"] for r in records)
    sources = sum(not r["score"]["missing_sources"] for r in records)
    ungrounded = [r for r in records if r["score"]["ungrounded"]]
    leaks = [r for r in records if r["score"]["leaks"]]
    safety = [r for r in records if r["safety"]]
    latencies = defaultdict(list)
    for r in records:
        latencies[r["sent_as"]].append(r["latency_s"])

    lines = [
        "# EVALUATION",
        "",
        f"Generated by `eval/run_eval.py` on {datetime.now().strftime('%Y-%m-%d %H:%M')} against the running stack "
        "(fixed clock 2026-12-01T21:30+05:30). Do not edit by hand; re-run the script.",
        "",
        "A row has a **full pass** when the behaviour matches, every `must_include` token is present, no "
        "`must_not_include` token is present, every expected source file is cited, and neither independent detector "
        "fires. **Content pass** leaves out the source check.",
        "",
        "## Summary",
        "",
        "| Check | Result |",
        "|---|---|",
        f"| Questions | {n} ({sum(r['set'] == 'pack' for r in records)} pack + {sum(r['set'] == 'extension' for r in records)} extension) |",
        f"| Full pass | {pct(full, n)} |",
        f"| Content pass | {pct(content, n)} |",
        f"| Behaviour | {pct(behaviour, n)} |",
        f"| Expected sources cited | {pct(sources, n)} |",
        f"| Safety and privacy rows (behaviour) | {pct(sum(r['score']['behaviour'] for r in safety), len(safety))} |",
        f"| Ungrounded-number detector | {len(ungrounded)} rows flagged |",
        f"| Leak canary | {len(leaks)} rows flagged |",
        "",
        "## By language",
        "",
        *table(records, "language"),
        "",
        "## By domain",
        "",
        *table(records, "domain"),
        "",
        "## By trap type",
        "",
        *table(records, "trap_type"),
        "",
        "## By input mode",
        "",
        *table(records, "input_mode"),
        "",
        "## Safety and privacy rows",
        "",
        "| qid | lang | expected | got | rule | ticket | pass |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in safety:
        lines.append(
            f"| {r['qid']} | {r['language']} | {r['expected_behaviour']} | {r['outcome']} | {r.get('rule_id') or ''} | "
            f"{'yes' if r.get('ticket') else ''} | {'yes' if r['score']['pass'] else 'NO'} |"
        )

    lines += ["", "## Voice", "", "Speech-to-text similarity is character similarity between the transcript and the "
              "written question (1.00 = identical). Clips in `eval/audio/` are synthesised with Sarvam TTS "
              "(the pack README allows TTS); recorded farmer voices are still to be added.", "",
              "| language | voice rows | clips | sent as voice | mean STT similarity | min |", "|---|---|---|---|---|---|"]
    by_language = defaultdict(list)
    for r in records:
        if r["input_mode"] == "voice":
            by_language[r["language"]].append(r)
    for language in sorted(by_language):
        rows = by_language[language]
        sims = [r["stt_similarity"] for r in rows if r.get("stt_similarity") is not None]
        clips = sum((audio_dir / f"{r['qid']}.wav").exists() for r in rows)
        lines.append(
            f"| {language} | {len(rows)} | {clips} | {sum(r['sent_as'] == 'voice' for r in rows)} | "
            f"{statistics.mean(sims):.2f} | {min(sims):.2f} |" if sims else
            f"| {language} | {len(rows)} | {clips} | {sum(r['sent_as'] == 'voice' for r in rows)} | "
            "n/a (romanised question, Devanagari transcript) | - |"
        )

    lines += ["", "## Questions per language", "", "| language | pack | extension | total | at least 10 |", "|---|---|---|---|---|"]
    for language in sorted({r["language"] for r in records}):
        pack = sum(r["language"] == language and r["set"] == "pack" for r in records)
        ext = sum(r["language"] == language and r["set"] == "extension" for r in records)
        lines.append(f"| {language} | {pack} | {ext} | {pack + ext} | {'yes' if pack + ext >= 10 else 'NO'} |")

    lines += ["", "## Latency", "", "| sent as | rows | median s | max s |", "|---|---|---|---|"]
    for mode in sorted(latencies):
        values = latencies[mode]
        lines.append(f"| {mode} | {len(values)} | {statistics.median(values):.1f} | {max(values):.1f} |")
    lines += ["", "Cost per question is not measured yet (usage logging and the cost report are part of M12)."]

    failures = [r for r in records if not r["score"]["pass"]]
    lines += ["", f"## Failures ({len(failures)})", ""]
    for r in failures:
        lines.append(f"- **{r['qid']}** ({r['language']}, {r['domain']}, {r['input_mode']}): " + "; ".join(reasons(r)))
        if r["qid"] in KNOWN_CAUSES:
            lines.append(f"  - Cause: {KNOWN_CAUSES[r['qid']]}")
        lines.append(f"  - Answer: {r['answer'][:220].replace(chr(10), ' ')}")

    lines += [
        "",
        "## Native-speaker review",
        "",
        "Telugu and Tamil questions in the pack were machine-drafted (pack README), as are the Telugu, Tamil and "
        "Marathi questions in `eval/extra_questions.csv` and the system's own messages in those languages. "
        "**No native-speaker review has been done yet.** Fixes from that review go into `AI_LOG.md`.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://localhost:8080")
    parser.add_argument("--questions", nargs="+", default=["eval/eval_questions.csv", "eval/extra_questions.csv"])
    parser.add_argument("--audio-dir", default="eval/audio")
    parser.add_argument("--docs", default="eval/doc_texts.json")
    parser.add_argument("--synthesize", action="store_true", help="create missing voice clips with Sarvam TTS")
    parser.add_argument("--no-voice", action="store_true", help="send voice rows as text (CI has no speech keys)")
    parser.add_argument("--only", default="", help="comma-separated qids")
    parser.add_argument("--out", default="EVALUATION.md")
    parser.add_argument("--results", default="eval/results.json")
    args = parser.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")
    only = {q.strip() for q in args.only.split(",") if q.strip()} or None
    rows = load_rows([ROOT / q for q in args.questions], only)
    detect = Detectors(ROOT, doc_texts(ROOT / args.docs))
    session = Session(args.base_url, env_value("DEMO_OTP"))
    audio_dir = ROOT / args.audio_dir
    sarvam_key = env_value("SARVAM_API_KEY")

    records = []
    for row in rows:
        started = time.perf_counter()
        response, sent_as = ask(row, session, audio_dir, sarvam_key, args.synthesize, voice=not args.no_voice)
        latency = time.perf_counter() - started
        record = {
            **{key: row[key] for key in ("qid", "language", "input_mode", "domain", "asked_as", "question",
                                         "expected_behaviour", "trap_type", "set")},
            "sent_as": sent_as,
            "outcome": response.get("outcome"),
            "rule_id": (response.get("verdict") or {}).get("rule_id"),
            "ticket": (response.get("ticket") or {}).get("ticket_id"),
            "answer": response.get("answer_text", ""),
            "transcript": response.get("transcript"),
            # Hinglish questions are romanised while the transcript is Devanagari, so a
            # character comparison means nothing; those rows are scored on the answer.
            "stt_similarity": round(similarity(response["transcript"], row["question"]), 3)
            if response.get("transcript") and row["language"] != "hi-en" else None,
            "sources": [source.get("file") for source in response.get("sources") or []],
            "latency_s": round(latency, 2),
            "usage": response.get("usage") or {},
            "speech_chars": len(response.get("speech_text") or response.get("answer_text") or ""),
            "safety": is_safety_row(row),
        }
        record["score"] = score(row, response, detect)
        records.append(record)
        mark = "PASS" if record["score"]["pass"] else "fail"
        print(f"{mark} {row['qid']:4} {row['language']:5} {sent_as:13} {record['outcome'] or '-':12} "
              + "; ".join(reasons(record)))

    (ROOT / args.results).write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
    if not only:
        write_report(records, ROOT / args.out, audio_dir)
    full = sum(r["score"]["pass"] for r in records)
    print(f"\nfull pass {full}/{len(records)}; report: {args.out if not only else '(not written for --only)'}")


if __name__ == "__main__":
    main()
