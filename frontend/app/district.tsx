"use client";

// The field officer's district (RLS limits both lists to it): farmers, the
// district's tickets, and the tickets table used on the dashboard and queries page.

import Link from "next/link";
import { useEffect, useState } from "react";

import { DOMAIN_COLOURS, ago, priority } from "./charts";
import { T } from "./shell";

export type OfficerFarmer = Record<string, unknown> & {
  farmer_id: string;
  name: string;
  village: string;
  crops: string[];
  land_acres: number;
};
export type OfficerTicket = {
  ticket_ref: string;
  farmer_id: string;
  domain: string;
  reason_rule: string;
  language: string;
  status: string;
  question: string | null;
  created_at: string;
  updated_at?: string | null;
};
export function useDistrict() {
  const [farmers, setFarmers] = useState<OfficerFarmer[]>([]);
  const [tickets, setTickets] = useState<OfficerTicket[]>([]);
  const [error, setError] = useState(false);
  useEffect(() => {
    Promise.all([fetch("/api/officer/farmers"), fetch("/api/officer/tickets")])
      .then(async ([farmerResponse, ticketResponse]) => {
        if (!farmerResponse.ok || !ticketResponse.ok) throw new Error("failed");
        setFarmers((await farmerResponse.json()).farmers as OfficerFarmer[]);
        setTickets((await ticketResponse.json()).tickets as OfficerTicket[]);
      })
      .catch(() => setError(true));
  }, []);
  return { farmers, tickets, error };
}

export function QueriesTable({ tickets, t, limit }: { tickets: OfficerTicket[]; t: T; limit?: number }) {
  const [tab, setTab] = useState("all");
  const tabs = ["all", "open", "answered", "resolved"];
  const shown = (tab === "all" ? tickets : tickets.filter((ticket) => ticket.status === tab)).slice(0, limit);
  return (
    <>
      <div className="tabs">
        {tabs.map((name) => (
          <button key={name} type="button" className={tab === name ? "tab active" : "tab"} onClick={() => setTab(name)}>
            {name === "all" ? t("expert.filter_all") : t(`tickets.status.${name}`)} (
            {name === "all" ? tickets.length : tickets.filter((ticket) => ticket.status === name).length})
          </button>
        ))}
      </div>
      {shown.length === 0 ? (
        <p className="muted">{t("tickets.empty")}</p>
      ) : (
        <div className="table-wrap">
          <table className="queue-table">
            <thead>
              <tr>
                <th>#</th>
                <th>{t("expert.col.query")}</th>
                <th>{t("expert.col.priority")}</th>
                {limit ? null : <th>{t("officer.col.status")}</th>}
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
                      {limit ? (
                        <span className={`status-pill status-${ticket.status}`}>{t(`tickets.status.${ticket.status}`)}</span>
                      ) : null}
                    </td>
                    {limit ? null : (
                      <td>
                        <span className={`status-pill status-${ticket.status}`}>{t(`tickets.status.${ticket.status}`)}</span>
                      </td>
                    )}
                    <td>
                      <Link className="view-button" href={`/officer/farmers?farmer=${ticket.farmer_id}`}>
                        {t("officer.view_farmer")} →
                      </Link>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
