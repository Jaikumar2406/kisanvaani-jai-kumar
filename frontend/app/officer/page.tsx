"use client";

import { useEffect, useState } from "react";

import { useI18n } from "../i18n";
import { FarmerCard, Header, Records, RecordsView, useSession } from "../shell";

// Field officer view (P42): farmers of the officer's own district only (RLS),
// masked, read-only, plus the district's tickets.

type FarmerRow = Record<string, unknown> & { farmer_id: string; name: string; village: string };
type TicketRow = { ticket_ref: string; farmer_id: string; domain: string; status: string; question: string | null };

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
            {farmers.length === 0 ? <p className="muted">{t("officer.empty")}</p> : null}
            <div className="cards">
              {farmers.map((farmer) => (
                <button key={farmer.farmer_id} type="button" className="record-card clickable" onClick={() => open(farmer.farmer_id)}>
                  <strong>
                    {farmer.farmer_id} · {farmer.name}
                  </strong>
                  <span className="muted">
                    {farmer.village} · {String(farmer.land_acres)} · {(farmer.crops as string[]).join(", ")}
                  </span>
                </button>
              ))}
            </div>

            <h2>{t("officer.tickets")}</h2>
            {tickets.length === 0 ? <p className="muted">{t("tickets.empty")}</p> : null}
            <ul className="queue">
              {tickets.map((ticket) => (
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
          </>
        )}
      </div>
    </main>
  );
}
