"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { LANGUAGE_NAMES, useI18n } from "../i18n";
import { Header, useSession } from "../shell";
import { useRecorder } from "../useRecorder";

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
  const me = useSession(applyProfile);
  const [text, setText] = useState("");
  const [playing, setPlaying] = useState<string | null>(null);
  const [answer, setAnswer] = useState<AskResponse | null>(null);
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [thinking, setThinking] = useState(false);
  const recorder = useRecorder(sendVoice);
  const photoInput = useRef<HTMLInputElement>(null);
  const [checkingPhoto, setCheckingPhoto] = useState(false);

  const loadTickets = useCallback(() => {
    fetch("/api/me/tickets")
      .then((response) => (response.ok ? response.json() : { tickets: [] }))
      .then((data) => setTickets((data.tickets as Ticket[]) || []))
      .catch(() => setTickets([]));
  }, []);

  useEffect(() => {
    loadTickets();
    // "Ask about this" on the records page arrives as ?q=...
    const prefill = new URLSearchParams(window.location.search).get("q");
    if (prefill) setText(prefill);
  }, [loadTickets]);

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

  // P39: a photo is checked for light and focus first; a poor one gets a retake card.
  async function sendPhoto(file: File) {
    setCheckingPhoto(true);
    setError(null);
    setAnswer(null);
    const form = new FormData();
    form.append("image", file, file.name || "photo.jpg");
    if (text.trim()) form.append("text", text);
    form.append("language", lang);
    try {
      const response = await fetch("/api/ask/photo", { method: "POST", body: form });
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
      setCheckingPhoto(false);
      if (photoInput.current) photoInput.current.value = "";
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

  const samples = list("ask.samples");

  return (
    <main>
      <div className="card">
        <Header title={t("app.title")} me={me} lang={lang} setLang={setLang} t={t} />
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
            <button
              type="button"
              className="secondary"
              onClick={() => photoInput.current?.click()}
              disabled={busy || thinking || checkingPhoto}
            >
              {checkingPhoto ? t("ask.checking_photo") : t("ask.photo")}
            </button>
            <input
              ref={photoInput}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              capture="environment"
              hidden
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) sendPhoto(file);
              }}
            />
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
                      <>
                        {ticket.messages.map((message, index) => (
                          <div key={index}>
                            {t("tickets.reply")}: {message.text}
                          </div>
                        ))}
                        {playing === ticket.ticket_id ? (
                          <audio controls autoPlay src={`/api/me/tickets/${ticket.ticket_id}/audio`} style={{ width: "100%" }} />
                        ) : (
                          <button type="button" className="secondary small" onClick={() => setPlaying(ticket.ticket_id)}>
                            {t("tickets.play")}
                          </button>
                        )}
                      </>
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
