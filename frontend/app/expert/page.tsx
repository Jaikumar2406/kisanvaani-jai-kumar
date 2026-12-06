"use client";

// Expert dashboard: the tickets in this expert's areas (RLS), how many are
// waiting, this expert's own replies and resolves (from the audit log), the
// last 7 days, the areas asked about, and shortcuts to the tools.

import Link from "next/link";
import { useEffect, useState } from "react";

import { Icon } from "../icons";
import { useI18n } from "../i18n";
import { DOMAIN_COLOURS, Donut, LineChart, ago, lastDays, priority } from "../charts";
import { Header, Stat, useSession } from "../shell";

type TicketRow = {
  ticket_ref: string;
  farmer_id: string;
  domain: string;
  reason_rule: string;
  language: string;
  status: string;
  question: string | null;
  created_at: string;
};
type Activity = { ts: string; action: string; resource: string | null };

export default function ExpertDashboard() {
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const [tickets, setTickets] = useState<TicketRow[]>([]);
  const [activity, setActivity] = useState<Activity[]>([]);
  const [tab, setTab] = useState<"open" | "answered">("open");

  useEffect(() => {
    fetch("/api/expert/tickets")
      .then((response) => (response.ok ? response.json() : { tickets: [] }))
      .then((data) => setTickets(data.tickets as TicketRow[]))
      .catch(() => setTickets([]));
    fetch("/api/expert/activity")
      .then((response) => (response.ok ? response.json() : { activity: [] }))
      .then((data) => setActivity(data.activity as Activity[]))
      .catch(() => setActivity([]));
    // Load once.
  }, []);

  const today = new Date().toISOString().slice(0, 10);
  const open = tickets.filter((ticket) => ticket.status === "open");
  const answered = tickets.filter((ticket) => ticket.status === "answered");
  const resolves = activity.filter((row) => row.action === "expert.resolve");
  const replies = activity.filter((row) => row.action === "expert.reply");
  const resolvedToday = resolves.filter((row) => row.ts.slice(0, 10) === today).length;
  const shown = (tab === "open" ? open : answered).slice(0, 6);

  const days = lastDays(7);
  const askedPerDay = days.map((day) => tickets.filter((ticket) => ticket.created_at.slice(0, 10) === day).length);
  const resolvedPerDay = days.map((day) => resolves.filter((row) => row.ts.slice(0, 10) === day).length);

  const areas = Object.entries(
    tickets.reduce<Record<string, number>>((counts, ticket) => {
      counts[ticket.domain] = (counts[ticket.domain] || 0) + 1;
      return counts;
    }, {}),
  )
    .sort((a, b) => b[1] - a[1])
    .map(([name, value]) => ({ name, value, colour: DOMAIN_COLOURS[name] || "#adb5bd" }));

  return (
    <main className="wide">
      <div className="card">
        <Header greet title={t("expert.welcome")} subtitle={t("expert.welcome_note")} me={me} lang={lang} setLang={setLang} t={t} />

        <div className="stats">
          <Stat icon="chat" tone="violet" label={t("expert.stat.pending")} value={String(open.length)} note={t("expert.stat.pending_note")} />
          <Stat
            icon="check"
            tone="green"
            label={t("expert.stat.resolved_today")}
            value={String(resolvedToday)}
            note={t("expert.stat.resolved_note", { n: resolves.length })}
          />
          <Stat icon="clock" tone="amber" label={t("expert.stat.answered")} value={String(answered.length)} />
          <Stat icon="users" tone="gold" label={t("expert.stat.total")} value={String(tickets.length)} note={t("expert.stat.total_note")} />
        </div>

        <div className="expert-grid">
          <section className="panel">
            <div className="panel-head">
              <h2>{t("expert.queue")}</h2>
              <Link href="/expert/queue">{t("expert.view_all")} →</Link>
            </div>
            <div className="tabs">
              <button type="button" className={tab === "open" ? "tab active" : "tab"} onClick={() => setTab("open")}>
                {t("tickets.status.open")} ({open.length})
              </button>
              <button type="button" className={tab === "answered" ? "tab active" : "tab"} onClick={() => setTab("answered")}>
                {t("tickets.status.answered")} ({answered.length})
              </button>
            </div>
            {shown.length === 0 ? (
              <p className="muted">{t("expert.empty")}</p>
            ) : (
              <div className="table-wrap">
                <table className="queue-table">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>{t("expert.col.query")}</th>
                      <th>{t("expert.col.priority")}</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {shown.map((ticket) => {
                      const level = priority(ticket.reason_rule);
                      return (
                        <tr key={ticket.ticket_ref}>
                          <td className="ref-cell">
                            <strong>{ticket.ticket_ref}</strong>
                            <span className="muted-cell">{ago(ticket.created_at, t)}</span>
                          </td>
                          <td className="query-cell">
                            <span className="query-text">{ticket.question}</span>
                            <span className="muted-cell">
                              {ticket.farmer_id} · {ticket.language}
                            </span>
                          </td>
                          <td className="chip-cell">
                            <span className={`chip priority-${level}`}>
                              {t(`expert.priority.${level}`)} · {ticket.reason_rule}
                            </span>
                            <span className="chip" style={{ color: DOMAIN_COLOURS[ticket.domain] || "#495057" }}>
                              {ticket.domain}
                            </span>
                          </td>
                          <td>
                            <Link className="view-button" href={`/expert/queue?ref=${ticket.ticket_ref}`}>
                              {t("expert.view")} →
                            </Link>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="panel">
            <h2>{t("expert.analytics")}</h2>
            <div className="legend">
              <span>
                <i style={{ background: "#2f9e44" }} /> {t("expert.legend.resolved")}
              </span>
              <span>
                <i style={{ background: "#1c7ed6" }} /> {t("expert.legend.asked")}
              </span>
            </div>
            <LineChart
              days={days}
              series={[
                { colour: "#2f9e44", values: resolvedPerDay },
                { colour: "#1c7ed6", values: askedPerDay },
              ]}
            />
          </section>

          <section className="panel">
            <h2>{t("expert.tools")}</h2>
            <div className="tool-grid">
              <Link className="tool tone-green" href="/knowledge">
                <Icon name="leaf" size={24} />
                <span>{t("expert.tool.search")}</span>
                <i>→</i>
              </Link>
              <Link className="tool tone-green" href="/expert/queue">
                <Icon name="records" size={24} />
                <span>{t("expert.tool.records")}</span>
                <i>→</i>
              </Link>
              <Link className="tool tone-violet" href="/expert/queue">
                <Icon name="chat" size={24} />
                <span>{t("expert.tool.reply")}</span>
                <i>→</i>
              </Link>
              <Link className="tool tone-violet" href="/expert/responses">
                <Icon name="check" size={24} />
                <span>{t("expert.tool.responses")}</span>
                <i>→</i>
              </Link>
            </div>
          </section>

          <section className="panel">
            <h2>{t("expert.categories")}</h2>
            <div className="donut-row">
              <Donut parts={areas} total={tickets.length} label={t("expert.total_short")} />
              <ul className="donut-legend">
                {areas.map((part) => (
                  <li key={part.name}>
                    <i style={{ background: part.colour }} />
                    {part.name}
                    <strong>{tickets.length ? Math.round((part.value / tickets.length) * 100) : 0}%</strong>
                  </li>
                ))}
              </ul>
            </div>
            <h3>{t("expert.recent")}</h3>
            {resolves.length === 0 ? (
              <p className="muted">{t("expert.no_resolves")}</p>
            ) : (
              <ul className="recent-list">
                {resolves.slice(0, 4).map((row) => (
                  <li key={row.ts}>
                    <Icon name="check" />
                    <span>{row.resource}</span>
                    <span className="muted-cell">{ago(row.ts, t)}</span>
                  </li>
                ))}
              </ul>
            )}
            <p className="muted">{t("expert.replies_count", { n: replies.length })}</p>
          </section>
        </div>
      </div>
    </main>
  );
}
