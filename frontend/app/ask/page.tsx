"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { useRecorder } from "../useRecorder";

type Me = {
  user_id: string;
  role: string;
  district: string | null;
  language: string | null;
};

type Source = {
  type: string;
  name: string;
  file: string | null;
  as_of: string | null;
};

type AskResponse = {
  outcome: string;
  language: string;
  transcript?: string | null;
  answer_text: string;
  audio_url?: string | null;
  sources: Source[];
  caveats: string[];
  confidence: number;
  needs_info: string[];
};

const SAMPLES = [
  "Soybean ka aaj ka bhav kya hai Indore mandi mein?",
  "मेरे ऑर्डर कहाँ हैं?",
  "What is the wheat rate in Ujjain?",
];

export default function AskPage() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [text, setText] = useState(SAMPLES[0]);
  const [answer, setAnswer] = useState<AskResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [thinking, setThinking] = useState(false);
  const recorder = useRecorder(sendVoice);

  useEffect(() => {
    fetch("/api/auth/me")
      .then((response) => {
        if (response.status === 401) {
          router.replace("/login");
          return null;
        }
        return response.json();
      })
      .then((data) => {
        if (data) setMe(data as Me);
      })
      .catch(() => setError("Cannot reach the server."));
  }, [router]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    setError(null);
    setAnswer(null);
    try {
      const response = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      if (response.status === 401) {
        router.replace("/login");
        return;
      }
      const data = await response.json();
      if (!response.ok) {
        setError(data.detail || "Request failed.");
        return;
      }
      setAnswer(data as AskResponse);
    } catch {
      setError("Cannot reach the server.");
    } finally {
      setBusy(false);
    }
  }

  async function sendVoice(blob: Blob) {
    setThinking(true);
    setError(null);
    setAnswer(null);
    const form = new FormData();
    form.append("audio", blob, "question.webm");
    try {
      const response = await fetch("/api/ask/voice", { method: "POST", body: form });
      if (response.status === 401) {
        router.replace("/login");
        return;
      }
      const data = await response.json();
      if (!response.ok) {
        setError(data.detail || "Voice request failed.");
        return;
      }
      setAnswer(data as AskResponse);
      if (data.transcript) setText(data.transcript as string);
    } catch {
      setError("Cannot reach the server.");
    } finally {
      setThinking(false);
    }
  }

  async function logout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.replace("/login");
  }

  return (
    <main>
      <div className="card">
        <div className="row" style={{ justifyContent: "space-between" }}>
          <div>
            <h1>Ask KisanVaani</h1>
            <p className="muted">
              {me
                ? `${me.role} · ${me.user_id}${me.district ? ` · ${me.district}` : ""}`
                : "Loading…"}
            </p>
          </div>
          <button type="button" className="secondary" onClick={logout}>
            Log out
          </button>
        </div>

        <form onSubmit={submit}>
          <label htmlFor="question">Your question</label>
          <textarea
            id="question"
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <div className="voice-row">
            <button
              type="button"
              className={recorder.recording ? "danger" : "secondary"}
              onClick={recorder.recording ? recorder.stop : recorder.start}
              disabled={busy || thinking}
            >
              {recorder.recording ? "Stop and send" : thinking ? "Thinking…" : "Speak"}
            </button>
            <span className="muted" style={{ margin: 0 }}>
              {recorder.recording
                ? "Recording…"
                : thinking
                  ? "Hearing and thinking…"
                  : "Or ask by voice in Hindi or Hinglish."}
            </span>
          </div>
          {recorder.error ? <p className="error">{recorder.error}</p> : null}
          <div className="samples">
            {SAMPLES.map((sample) => (
              <button key={sample} type="button" onClick={() => setText(sample)}>
                {sample}
              </button>
            ))}
          </div>
          <button type="submit" disabled={busy}>
            {busy ? "Asking…" : "Ask"}
          </button>
        </form>

        {error ? <p className="error">{error}</p> : null}

        {answer ? (
          <div className="answer">
            <strong>{answer.outcome === "answered" ? "Answer" : answer.outcome}</strong>
            {answer.transcript ? (
              <p className="muted" style={{ marginTop: 6 }}>
                You said: {answer.transcript}
              </p>
            ) : null}
            <div style={{ marginTop: 6 }}>{answer.answer_text}</div>
            {answer.audio_url ? (
              <audio controls autoPlay src={answer.audio_url} style={{ marginTop: 10, width: "100%" }} />
            ) : null}
            <p className="muted" style={{ marginTop: 10 }}>
              Confidence {Math.round(answer.confidence * 100)}%
            </p>
            {answer.caveats.length > 0 ? (
              <p className="muted" style={{ marginTop: 10 }}>
                {answer.caveats.join(" ")}
              </p>
            ) : null}
            {answer.sources.length > 0 ? (
              <ul className="sources">
                {answer.sources.map((source, index) => (
                  <li key={`${source.name}-${index}`}>
                    {source.name}
                    {source.file ? ` · ${source.file}` : ""}
                    {source.as_of ? ` · as of ${source.as_of}` : ""}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}
      </div>
    </main>
  );
}
