"use client";

// The assistant (M3-M10): ask by typing, speaking or sending a photo, and see
// the answer with its sources, spoken reply and any expert ticket. Shared by
// the ask page and the farmer dashboard, together with the farmer's tickets.

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { Icon } from "./icons";
import { LANGUAGE_NAMES, Lang } from "./i18n";
import { T } from "./shell";
import { useRecorder } from "./useRecorder";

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

export type Ticket = {
  ticket_id: string;
  status: string;
  question: string | null;
  created_at: string | null;
  messages: { author_role: string; text: string }[];
};

export function useTickets() {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const reload = useCallback(() => {
    fetch("/api/me/tickets")
      .then((response) => (response.ok ? response.json() : { tickets: [] }))
      .then((data) => setTickets((data.tickets as Ticket[]) || []))
      .catch(() => setTickets([]));
  }, []);
  useEffect(() => {
    reload();
  }, [reload]);
  return { tickets, reload };
}

export function Assistant({
  t,
  lang,
  samples,
  prefill,
  onTicket,
  compact,
}: {
  t: T;
  lang: Lang;
  samples: string[];
  prefill?: string;
  onTicket?: () => void;
  compact?: boolean;
}) {
  const router = useRouter();
  const [text, setText] = useState("");
  const [answer, setAnswer] = useState<AskResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [thinking, setThinking] = useState(false);
  const recorder = useRecorder(sendVoice);
  const photoInput = useRef<HTMLInputElement>(null);
  const [checkingPhoto, setCheckingPhoto] = useState(false);

  useEffect(() => {
    if (prefill) setText(prefill);
  }, [prefill]);

  function show(data: AskResponse) {
    setAnswer(data);
    if (data.ticket) onTicket?.();
  }

  async function post(url: string, init: RequestInit): Promise<void> {
    const response = await fetch(url, init);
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
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    setError(null);
    setAnswer(null);
    try {
      // Typed text carries its own language; the reply follows the question.
      await post("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
    } catch {
      setError(t("common.cannot_reach"));
    } finally {
      setBusy(false);
    }
  }

  // P39-P40: a photo is checked for light and focus first; a poor one gets a retake card.
  async function sendPhoto(file: File) {
    setCheckingPhoto(true);
    setError(null);
    setAnswer(null);
    const form = new FormData();
    form.append("image", file, file.name || "photo.jpg");
    if (text.trim()) form.append("text", text);
    form.append("language", lang);
    try {
      await post("/api/ask/photo", { method: "POST", body: form });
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
      await post("/api/ask/voice", { method: "POST", body: form });
    } catch {
      setError(t("common.cannot_reach"));
    } finally {
      setThinking(false);
    }
  }

  const listening = recorder.recording;
  const status = listening
    ? t("ask.recording")
    : thinking
      ? t("ask.hearing")
      : t("ask.voice_hint", { language: LANGUAGE_NAMES[lang] });

  return (
    <>
      <div className={compact ? "assistant compact" : "assistant"}>
        <div className="assistant-main">
          <div className="assistant-head">
            <strong>{t("ask.ai_title")}</strong>
            <span className="online">{t("ask.online")}</span>
          </div>
          <p className="muted">{t("ask.ai_note")}</p>

          <div className={listening ? "mic-stage listening" : "mic-stage"}>
            <span className="wave" aria-hidden="true">
              {Array.from({ length: 9 }, (_, index) => (
                <i key={index} />
              ))}
            </span>
            <button
              type="button"
              className={listening ? "mic on" : "mic"}
              onClick={listening ? recorder.stop : recorder.start}
              disabled={busy || thinking}
              aria-label={listening ? t("ask.stop_send") : t("ask.speak")}
            >
              <Icon name="mic" size={34} />
            </button>
            <span className="wave" aria-hidden="true">
              {Array.from({ length: 9 }, (_, index) => (
                <i key={index} />
              ))}
            </span>
          </div>
          <p className="mic-status">{status}</p>
          <button
            type="button"
            className={listening ? "danger talk" : "talk"}
            onClick={listening ? recorder.stop : recorder.start}
            disabled={busy || thinking}
          >
            {listening ? t("ask.stop_send") : thinking ? t("ask.thinking") : t("ask.speak")}
          </button>
          {recorder.error ? <p className="error">{t(`mic.${recorder.error}`)}</p> : null}

          <form onSubmit={submit} className="ask-form">
            <label htmlFor="question">{t("ask.your_question")}</label>
            <div className="ask-row">
              <textarea
                id="question"
                value={text}
                placeholder={samples[0] || ""}
                onChange={(event) => setText(event.target.value)}
              />
            </div>
            <div className="voice-row">
              <button
                type="button"
                className="secondary"
                onClick={() => photoInput.current?.click()}
                disabled={busy || thinking || checkingPhoto}
              >
                <Icon name="camera" /> {checkingPhoto ? t("ask.checking_photo") : t("ask.photo")}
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
              <button type="submit" disabled={busy}>
                <Icon name="send" /> {busy ? t("ask.asking") : t("ask.ask")}
              </button>
            </div>
          </form>
        </div>

        <aside className="quick">
          <h3>{t("ask.quick")}</h3>
          {samples.map((sample) => (
            <button key={sample} type="button" onClick={() => setText(sample)}>
              <span className="quick-icon">
                <Icon name="chat" />
              </span>
              {sample}
            </button>
          ))}
        </aside>
      </div>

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
    </>
  );
}

export function MyTickets({ tickets, t }: { tickets: Ticket[]; t: T }) {
  const [playing, setPlaying] = useState<string | null>(null);
  if (tickets.length === 0) return <p className="muted">{t("tickets.empty")}</p>;
  return (
    <ul className="ticket-list">
      {tickets.map((ticket) => (
        <li key={ticket.ticket_id}>
          <strong>{ticket.ticket_id}</strong>{" "}
          <span className={`status-pill status-${ticket.status}`}>{t(`tickets.status.${ticket.status}`)}</span>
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
  );
}
