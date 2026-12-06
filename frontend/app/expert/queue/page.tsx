"use client";

import { useCallback, useEffect, useState } from "react";

import { LANGUAGE_NAMES, LANGUAGES, Lang, useI18n } from "../../i18n";
import { FarmerCard, Header, Records, RecordsView, Stat, useSession } from "../../shell";

// Expert dashboard (P41): tickets in the expert's domains only (RLS), the
// question with what the assistant would have said, the ticket farmer's masked
// records while the ticket is open, and reply / resolve.

type TicketRow = {
  ticket_ref: string;
  domain: string;
  reason_rule: string;
  language: string;
  status: string;
  question: string | null;
  created_at: string;
};

type Detail = TicketRow & {
  context: {
    intents?: string[];
    facts?: { key: string; value: string | number; unit?: string | null }[];
    draft?: string | null;
    sources?: string[];
  };
  messages: { author_role: string; text: string; created_at: string }[];
};

type FarmerRecords = { farmer: Record<string, unknown>; records: Records };

export default function ExpertQueuePage() {
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const [status, setStatus] = useState("");
  const [queue, setQueue] = useState<TicketRow[]>([]);
  const [all, setAll] = useState<TicketRow[]>([]);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [farmer, setFarmer] = useState<FarmerRecords | null>(null);
  const [reply, setReply] = useState("");
  const [replyLang, setReplyLang] = useState<Lang>("en");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadQueue = useCallback(() => {
    fetch("/api/expert/tickets")
      .then((response) => (response.ok ? response.json() : Promise.reject(response.status)))
      .then((data) => {
        const tickets = data.tickets as TicketRow[];
        setAll(tickets);
        setQueue(status ? tickets.filter((ticket) => ticket.status === status) : tickets);
      })
      .catch(() => setError(t("common.request_failed")));
  }, [status, t]);

  // The summary strip counts every ticket the expert can see (their domains only).
  const openTickets = all.filter((ticket) => ticket.status === "open");
  const oldest = openTickets.map((ticket) => ticket.created_at).sort()[0];
  const byDomain = Object.entries(
    openTickets.reduce<Record<string, number>>((counts, ticket) => {
      counts[ticket.domain] = (counts[ticket.domain] || 0) + 1;
      return counts;
    }, {}),
  );

  useEffect(loadQueue, [status]);

  // Opened from the dashboard's "View" button: /expert/queue?ref=TKT-00033
  useEffect(() => {
    const ref = new URLSearchParams(window.location.search).get("ref");
    if (ref) open(ref);
    // Once, on arrival.
  }, []);

  async function open(ref: string) {
    setNote(null);
    setError(null);
    setFarmer(null);
    const [ticket, records] = await Promise.all([
      fetch(`/api/expert/tickets/${ref}`),
      fetch(`/api/expert/tickets/${ref}/records`),
    ]);
    if (!ticket.ok) {
      setError(t("common.request_failed"));
      return;
    }
    const data = (await ticket.json()) as Detail;
    setDetail(data);
    setReplyLang((LANGUAGES as readonly string[]).includes(data.language) ? (data.language as Lang) : "en");
    setFarmer(records.ok ? ((await records.json()) as FarmerRecords) : null);
  }

  async function act(path: "reply" | "resolve") {
    if (!detail) return;
    setBusy(true);
    setError(null);
    try {
      const response = await fetch(`/api/expert/tickets/${detail.ticket_ref}/${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: path === "reply" ? JSON.stringify({ text: reply, language: replyLang }) : undefined,
      });
      if (!response.ok) {
        setError(t("common.request_failed"));
        return;
      }
      if (path === "reply") {
        setReply("");
        await open(detail.ticket_ref);
      } else {
        setDetail(null);
        setFarmer(null);
        setNote(t("expert.resolved_note"));
      }
      loadQueue();
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <div className="card wide">
        <Header title={t("expert.queue_title")} me={me} lang={lang} setLang={setLang} t={t} />
        <div className="stats">
          <Stat icon="clock" tone="amber" label={t("expert.stat.open")} value={String(openTickets.length)} />
          <Stat
            icon="check"
            tone="green"
            label={t("expert.stat.answered")}
            value={String(all.filter((ticket) => ticket.status === "answered").length)}
          />
          <Stat icon="pulse" tone="violet" label={t("expert.stat.oldest")} value={oldest ? oldest.slice(0, 10) : "–"} />
          <Stat
            icon="ticket"
            tone="gold"
            label={t("expert.stat.domains")}
            value={String(byDomain.length)}
            note={byDomain.length ? byDomain.map(([domain, count]) => `${domain} ${count}`).join(" · ") : "–"}
          />
        </div>
        <div className="row">
          {["", "open", "answered"].map((value) => (
            <button
              key={value || "all"}
              type="button"
              className={status === value ? "tab active" : "tab"}
              onClick={() => setStatus(value)}
            >
              {value ? t(`tickets.status.${value}`) : t("expert.filter_all")}
            </button>
          ))}
        </div>
        {error ? <p className="error">{error}</p> : null}
        {note ? <p className="muted">{note}</p> : null}

        <div className="split">
          <ul className="queue">
            {queue.length === 0 ? <li className="muted">{t("expert.empty")}</li> : null}
            {queue.map((ticket) => (
              <li key={ticket.ticket_ref}>
                <button
                  type="button"
                  className={detail?.ticket_ref === ticket.ticket_ref ? "queue-item active" : "queue-item"}
                  onClick={() => open(ticket.ticket_ref)}
                >
                  <span className="queue-head">
                    <strong>{ticket.ticket_ref}</strong>
                    <span className={`status-pill status-${ticket.status}`}>{t(`tickets.status.${ticket.status}`)}</span>
                  </span>
                  <span className="queue-meta">
                    {ticket.domain} · {ticket.reason_rule} · {ticket.language}
                  </span>
                  <span className="queue-question">{ticket.question}</span>
                </button>
              </li>
            ))}
          </ul>

          <section className="detail">
            {!detail ? (
              <p className="muted">{t("expert.select")}</p>
            ) : (
              <>
                <h2>{detail.ticket_ref}</h2>
                <p className="muted">
                  {t("expert.meta", { domain: detail.domain, rule: detail.reason_rule, language: detail.language })}
                </p>
                <h3>{t("expert.question")}</h3>
                <p lang={detail.language}>{detail.question}</p>

                <h3>{t("expert.draft")}</h3>
                {detail.context.draft ? (
                  <p className="draft" lang={detail.language}>
                    {detail.context.draft}
                  </p>
                ) : (
                  <p className="muted">{t("expert.no_draft")}</p>
                )}
                {detail.context.sources && detail.context.sources.length > 0 ? (
                  <p className="muted">
                    {t("ask.sources")}: {detail.context.sources.join(", ")}
                  </p>
                ) : null}
                {detail.context.facts && detail.context.facts.length > 0 ? (
                  <details>
                    <summary>{t("expert.facts")}</summary>
                    <ul className="sources">
                      {detail.context.facts.map((fact, index) => (
                        <li key={index}>
                          {fact.key}: {String(fact.value).slice(0, 160)} {fact.unit || ""}
                        </li>
                      ))}
                    </ul>
                  </details>
                ) : null}

                {farmer ? (
                  <>
                    <h3>{t("expert.farmer")}</h3>
                    <FarmerCard farmer={farmer.farmer} t={t} />
                    <RecordsView records={farmer.records} t={t} />
                  </>
                ) : null}

                <h3>{t("expert.messages")}</h3>
                {detail.messages.length === 0 ? <p className="muted">{t("tickets.waiting")}</p> : null}
                {detail.messages.map((message, index) => (
                  <p key={index} className="reply">
                    {message.text}
                  </p>
                ))}

                <label htmlFor="reply">{t("expert.reply")}</label>
                <textarea id="reply" value={reply} onChange={(event) => setReply(event.target.value)} />
                <div className="row">
                  <label className="language-picker">
                    <span>{t("expert.reply_language")}</span>
                    <select value={replyLang} onChange={(event) => setReplyLang(event.target.value as Lang)}>
                      {LANGUAGES.map((code) => (
                        <option key={code} value={code}>
                          {LANGUAGE_NAMES[code]}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button type="button" disabled={busy || !reply.trim()} onClick={() => act("reply")}>
                    {busy ? t("expert.sending") : t("expert.send")}
                  </button>
                  <button type="button" className="secondary" disabled={busy} onClick={() => act("resolve")}>
                    {t("expert.resolve")}
                  </button>
                </div>
              </>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}
