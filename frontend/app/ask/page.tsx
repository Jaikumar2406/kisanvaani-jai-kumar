"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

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
  answer_text: string;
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
            <div style={{ marginTop: 6 }}>{answer.answer_text}</div>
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
