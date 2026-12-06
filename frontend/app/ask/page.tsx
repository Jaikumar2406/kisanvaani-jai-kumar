"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { LANGUAGE_NAMES, LanguagePicker, useI18n } from "../i18n";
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
  ticket?: { ticket_id: string; status: string } | null;
};

type Ticket = {
  ticket_id: string;
  status: string;
  question: string | null;
  created_at: string | null;
  messages: { author_role: string; text: string }[];
};

export default function AskPage() {
  const router = useRouter();
  const { lang, setLang, applyProfile, t, list } = useI18n();
  const [me, setMe] = useState<Me | null>(null);
  const [text, setText] = useState("");
  const [answer, setAnswer] = useState<AskResponse | null>(null);
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [thinking, setThinking] = useState(false);
  const recorder = useRecorder(sendVoice);

  const loadTickets = useCallback(() => {
    fetch("/api/me/tickets")
      .then((response) => (response.ok ? response.json() : { tickets: [] }))
      .then((data) => setTickets((data.tickets as Ticket[]) || []))
      .catch(() => setTickets([]));
  }, []);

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
        if (data) {
          setMe(data as Me);
          applyProfile((data as Me).language);
        }
      })
      .catch(() => setError(t("common.cannot_reach")));
    loadTickets();
    // Load once; a language change must not refetch the profile.
  }, [router, loadTickets]);

  function show(data: AskResponse) {
    setAnswer(data);
    if (data.ticket) loadTickets();
  }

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
        // Typed text carries its own language; the reply follows the question.
        body: JSON.stringify({ text }),
      });
      if (response.status === 401) {
        router.replace("/login");
        return;
      }
      const data = await response.json();
      if (!response.ok) {
        setError(t("common.request_failed"));
        return;
      }
      show(data as AskResponse);
    } catch {
      setError(t("common.cannot_reach"));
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
    // Speech is heard in the language chosen on screen.
    form.append("language", lang);
    try {
      const response = await fetch("/api/ask/voice", { method: "POST", body: form });
      if (response.status === 401) {
        router.replace("/login");
        return;
      }
      const data = await response.json();
      if (!response.ok) {
        setError(t("common.request_failed"));
        return;
      }
      show(data as AskResponse);
      if (data.transcript) setText(data.transcript as string);
    } catch {
      setError(t("common.cannot_reach"));
    } finally {
      setThinking(false);
    }
  }

  async function logout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.replace("/login");
  }

  const samples = list("ask.samples");

  return (
    <main>
      <div className="card">
        <div className="row" style={{ justifyContent: "space-between" }}>
          <div>
            <h1>{t("app.title")}</h1>
            <p className="muted">
              {me
                ? `${me.role} · ${me.user_id}${me.district ? ` · ${me.district}` : ""}`
                : t("common.loading")}
            </p>
          </div>
          <div className="row">
            <LanguagePicker lang={lang} onChange={setLang} label={t("common.language")} />
            <button type="button" className="secondary" onClick={logout}>
              {t("common.log_out")}
            </button>
          </div>
        </div>
        <p className="muted">{t("app.tagline")}</p>

        <form onSubmit={submit}>
          <label htmlFor="question">{t("ask.your_question")}</label>
          <textarea
            id="question"
            value={text}
            placeholder={samples[0] || ""}
            onChange={(event) => setText(event.target.value)}
          />
          <div className="voice-row">
            <button
              type="button"
              className={recorder.recording ? "danger" : "secondary"}
              onClick={recorder.recording ? recorder.stop : recorder.start}
              disabled={busy || thinking}
            >
              {recorder.recording ? t("ask.stop_send") : thinking ? t("ask.thinking") : t("ask.speak")}
            </button>
            <span className="muted" style={{ margin: 0 }}>
              {recorder.recording
                ? t("ask.recording")
                : thinking
                  ? t("ask.hearing")
                  : t("ask.voice_hint", { language: LANGUAGE_NAMES[lang] })}
            </span>
          </div>
          {recorder.error ? <p className="error">{t(`mic.${recorder.error}`)}</p> : null}
          <div className="samples">
            {samples.map((sample) => (
              <button key={sample} type="button" onClick={() => setText(sample)}>
                {sample}
              </button>
            ))}
          </div>
          <button type="submit" disabled={busy}>
            {busy ? t("ask.asking") : t("ask.ask")}
          </button>
        </form>

        {error ? <p className="error">{error}</p> : null}

        {answer ? (
          <div className={`answer outcome-${answer.outcome}`}>
            <strong>{t(`outcome.${answer.outcome}`)}</strong>
            {answer.transcript ? (
              <p className="muted" style={{ marginTop: 6 }}>
                {t("ask.you_said", { text: answer.transcript })}
              </p>
            ) : null}
            <div style={{ marginTop: 6 }} lang={answer.language}>
              {answer.answer_text}
            </div>
            {answer.audio_url ? (
              <audio controls autoPlay src={answer.audio_url} style={{ marginTop: 10, width: "100%" }} />
            ) : null}
            {answer.ticket ? (
              <p className="muted" style={{ marginTop: 10 }}>
                {t("ask.ticket", {
                  id: answer.ticket.ticket_id,
                  status: t(`tickets.status.${answer.ticket.status}`),
                })}
              </p>
            ) : null}
            {answer.outcome === "answered" ? (
              <p className="muted" style={{ marginTop: 10 }}>
                {t("ask.confidence", { value: Math.round(answer.confidence * 100) })}
              </p>
            ) : null}
            {answer.sources.length > 0 ? (
              <>
                <p className="muted" style={{ marginTop: 10, marginBottom: 0 }}>
                  {t("ask.sources")}
                </p>
                <ul className="sources">
                  {answer.sources.map((source, index) => (
                    <li key={`${source.name}-${index}`}>
                      {source.name}
                      {source.file ? ` · ${source.file}` : ""}
                      {source.as_of ? ` · ${t("ask.as_of", { date: source.as_of })}` : ""}
                    </li>
                  ))}
                </ul>
              </>
            ) : null}
          </div>
        ) : null}

        {me?.role === "farmer" ? (
          <section className="tickets">
            <h2>{t("tickets.title")}</h2>
            {tickets.length === 0 ? (
              <p className="muted">{t("tickets.empty")}</p>
            ) : (
              <ul>
                {tickets.map((ticket) => (
                  <li key={ticket.ticket_id}>
                    <strong>{ticket.ticket_id}</strong> · {t(`tickets.status.${ticket.status}`)}
                    {ticket.question ? <div className="muted">{ticket.question}</div> : null}
                    {ticket.messages.length > 0 ? (
                      ticket.messages.map((message, index) => (
                        <div key={index}>
                          {t("tickets.reply")}: {message.text}
                        </div>
                      ))
                    ) : (
                      <div className="muted">{t("tickets.waiting")}</div>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>
        ) : null}
      </div>
    </main>
  );
}
