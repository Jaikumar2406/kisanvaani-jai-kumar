"use client";

import { useEffect, useState } from "react";

import { useI18n } from "../i18n";
import { FarmerCard, Header, Records, RecordsView, Stat, useSession } from "../shell";

// Field officer dashboard (P42): farmers of the officer's own district only
// (RLS), masked, read-only, the district's questions by day, and its tickets.

type FarmerRow = Record<string, unknown> & { farmer_id: string; name: string; village: string };
type TicketRow = {
  ticket_ref: string;
  farmer_id: string;
  domain: string;
  status: string;
  question: string | null;
  created_at?: string | null;
};

function QuestionsByDay({ tickets, label }: { tickets: TicketRow[]; label: (day: string) => string }) {
  // Days that have tickets, oldest first, open and closed stacked.
  const days = new Map<string, { open: number; done: number }>();
  for (const ticket of tickets) {
    const day = (ticket.created_at || "").slice(0, 10);
    if (!day) continue;
    const entry = days.get(day) || { open: 0, done: 0 };
    if (ticket.status === "open") entry.open += 1;
    else entry.done += 1;
    days.set(day, entry);
  }
  const rows = [...days.entries()].sort(([a], [b]) => a.localeCompare(b)).slice(-10);
  const max = Math.max(1, ...rows.map(([, value]) => value.open + value.done));
  if (rows.length === 0) return null;
  return (
    <div className="bars" role="img" aria-label={label("")}>
      {rows.map(([day, value]) => (
        <div className="bar-col" key={day} title={label(day)}>
          <span className="bar-num">{value.open + value.done}</span>
          <div className="bar-stack" style={{ height: `${((value.open + value.done) / max) * 100}%` }}>
            <i className="bar-done" style={{ flex: value.done }} />
            <i className="bar-open" style={{ flex: value.open }} />
          </div>
          <span className="bar-day">{day.slice(5)}</span>
        </div>
      ))}
    </div>
  );
}

export default function OfficerPage() {
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const [farmers, setFarmers] = useState<FarmerRow[]>([]);
  const [tickets, setTickets] = useState<TicketRow[]>([]);
  const [selected, setSelected] = useState<{ farmer: Record<string, unknown>; records: Records } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([fetch("/api/officer/farmers"), fetch("/api/officer/tickets")])
      .then(async ([farmerResponse, ticketResponse]) => {
        if (!farmerResponse.ok || !ticketResponse.ok) throw new Error("failed");
        setFarmers((await farmerResponse.json()).farmers as FarmerRow[]);
        setTickets((await ticketResponse.json()).tickets as TicketRow[]);
      })
      .catch(() => setError(t("common.request_failed")));
    // Load once.
  }, []);

  async function open(farmerId: string) {
    const response = await fetch(`/api/officer/farmers/${farmerId}`);
    if (!response.ok) {
      setError(t("common.request_failed"));
      return;
    }
    setSelected(await response.json());
  }

  const openCount = tickets.filter((ticket) => ticket.status === "open").length;
  const doneShare = tickets.length ? Math.round(((tickets.length - openCount) / tickets.length) * 100) : 0;

  return (
    <main>
      <div className="card wide">
        <Header title={t("officer.title")} me={me} lang={lang} setLang={setLang} t={t} />
        {error ? <p className="error">{error}</p> : null}

        {selected ? (
          <>
            <button type="button" className="secondary" onClick={() => setSelected(null)}>
              {t("officer.back")}
            </button>
            <FarmerCard farmer={selected.farmer} t={t} />
            <RecordsView records={selected.records} t={t} />
          </>
        ) : (
          <>
            <div className="stats">
              <Stat icon="users" tone="green" label={t("officer.stat.farmers")} value={String(farmers.length)} />
              <Stat icon="chat" tone="amber" label={t("officer.stat.open")} value={String(openCount)} />
              <Stat icon="check" tone="violet" label={t("officer.stat.done")} value={`${doneShare}%`} />
            </div>

            <div className="dash-grid">
              <section className="panel">
                <h2>{t("officer.trend")}</h2>
                {tickets.length ? (
                  <>
                    <QuestionsByDay tickets={tickets} label={(day) => t("officer.trend_day", { day })} />
                    <div className="legend">
                      <span>
                        <i className="bar-open" /> {t("tickets.status.open")}
                      </span>
                      <span>
                        <i className="bar-done" /> {t("officer.closed")}
                      </span>
                    </div>
                  </>
                ) : (
                  <p className="muted">{t("tickets.empty")}</p>
                )}
              </section>

              <section className="panel">
                <h2>{t("officer.tickets")}</h2>
                {tickets.length === 0 ? <p className="muted">{t("tickets.empty")}</p> : null}
                <ul className="queue">
                  {tickets.slice(0, 6).map((ticket) => (
                    <li key={ticket.ticket_ref} className="queue-row">
                      <span className="queue-head">
                        <strong>{ticket.ticket_ref}</strong>
                        <span className={`status-pill status-${ticket.status}`}>{t(`tickets.status.${ticket.status}`)}</span>
                      </span>
                      <span className="queue-meta">
                        {ticket.farmer_id} · {ticket.domain}
                      </span>
                      <span className="queue-question">{ticket.question}</span>
                    </li>
                  ))}
                </ul>
              </section>

              <section className="panel wide">
                <h2>{t("officer.farmers")}</h2>
                {farmers.length === 0 ? <p className="muted">{t("officer.empty")}</p> : null}
                <div className="cards">
                  {farmers.map((farmer) => (
                    <button
                      key={farmer.farmer_id}
                      type="button"
                      className="record-card clickable"
                      onClick={() => open(farmer.farmer_id)}
                    >
                      <strong>
                        {farmer.farmer_id} · {farmer.name}
                      </strong>
                      <span className="muted">
                        {farmer.village} · {String(farmer.land_acres)} · {(farmer.crops as string[]).join(", ")}
                      </span>
                    </button>
                  ))}
                </div>
              </section>
            </div>
          </>
        )}
      </div>
    </main>
  );
}
