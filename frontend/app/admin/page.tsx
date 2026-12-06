"use client";

// Admin dashboard (P43): staff accounts, document versions, safety events and
// ticket counts. Read-only, and with no farmer records at all: the database
// returns none to the admin role, and tickets arrive only as counts.

import { useEffect, useState } from "react";

import { useI18n } from "../i18n";
import { Header, useSession } from "../shell";

type Overview = {
  staff: { staff_id: string; name: string; role: string; district: string | null; domains: string[]; languages: string[] }[];
  documents: {
    doc_id: string;
    title: string;
    format: string;
    language: string;
    domain: string;
    version: string;
    effective_from: string | null;
    superseded_by: string | null;
    is_current: boolean;
  }[];
  safety_events: {
    recent: { created_at: string; stage: string; rule_id: string | null; verdict: string; outcome: string | null; language: string | null }[];
    by_rule: { rule_id: string; verdict: string; count: number }[];
  };
  tickets: { status: string; domain: string; count: number }[];
  data_quality: { issue: string; count: number }[];
};

function sum(rows: { count: number }[]): number {
  return rows.reduce((total, row) => total + row.count, 0);
}

export default function AdminPage() {
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/admin/overview")
      .then((response) => (response.ok ? response.json() : Promise.reject(response.status)))
      .then((value) => setData(value as Overview))
      .catch((status) => setError(status === 403 ? t("admin.forbidden") : t("common.request_failed")));
    // Load once.
  }, []);

  const openTickets = data ? sum(data.tickets.filter((row) => row.status === "open")) : 0;

  return (
    <main className="wide">
      <div className="card">
        <Header title={t("admin.title")} me={me} lang={lang} setLang={setLang} t={t} />
        <p className="muted">{t("admin.note")}</p>
        {error ? <p className="error">{error}</p> : null}
        {!data && !error ? <p className="muted">{t("common.loading")}</p> : null}
        {data ? (
          <>
            <div className="stats">
              <div className="stat">
                <span className="stat-label">{t("admin.stat.staff")}</span>
                <strong className="stat-value">{data.staff.length}</strong>
              </div>
              <div className="stat">
                <span className="stat-label">{t("admin.stat.documents")}</span>
                <strong className="stat-value">
                  {data.documents.filter((doc) => doc.is_current).length}/{data.documents.length}
                </strong>
                <span className="stat-note">{t("admin.current")}</span>
              </div>
              <div className="stat">
                <span className="stat-label">{t("admin.stat.events")}</span>
                <strong className="stat-value">{sum(data.safety_events.by_rule)}</strong>
              </div>
              <div className="stat">
                <span className="stat-label">{t("admin.stat.open_tickets")}</span>
                <strong className="stat-value">{openTickets}</strong>
              </div>
            </div>

            <div className="dash-grid">
              <section className="panel wide">
                <h2>{t("admin.documents")}</h2>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>{t("admin.col.doc")}</th>
                        <th>{t("admin.col.domain")}</th>
                        <th>{t("admin.col.language")}</th>
                        <th>{t("admin.col.version")}</th>
                        <th>{t("admin.col.from")}</th>
                        <th>{t("admin.col.status")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.documents.map((doc) => (
                        <tr key={doc.doc_id}>
                          <td>
                            <strong>{doc.title}</strong>
                            <div className="muted">{doc.doc_id} · {doc.format}</div>
                          </td>
                          <td>{doc.domain}</td>
                          <td>{doc.language}</td>
                          <td>v{doc.version}</td>
                          <td>{doc.effective_from || "–"}</td>
                          <td>
                            {doc.is_current ? (
                              <span className="status-pill status-delivered">{t("admin.current")}</span>
                            ) : (
                              <span className="status-pill status-stale">
                                {t("admin.superseded", { by: doc.superseded_by || "" })}
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="panel">
                <h2>{t("admin.events")}</h2>
                {data.safety_events.by_rule.length === 0 ? (
                  <p className="muted">{t("admin.no_events")}</p>
                ) : (
                  <ul className="bar-list">
                    {data.safety_events.by_rule.map((row) => (
                      <li key={`${row.rule_id}-${row.verdict}`}>
                        <span>
                          <strong>{row.rule_id}</strong> · {row.verdict}
                        </span>
                        <span>{row.count}</span>
                      </li>
                    ))}
                  </ul>
                )}
                {data.safety_events.recent.length > 0 ? (
                  <>
                    <h3>{t("admin.recent")}</h3>
                    <ul className="event-list">
                      {data.safety_events.recent.slice(0, 12).map((event, index) => (
                        <li key={index}>
                          <span className="muted">{event.created_at.slice(0, 16).replace("T", " ")}</span>{" "}
                          {event.stage} · {event.rule_id || "–"} · {event.verdict} · {event.language || "–"}
                        </li>
                      ))}
                    </ul>
                  </>
                ) : null}
                <p className="muted">{t("admin.events_note")}</p>
              </section>

              <section className="panel">
                <h2>{t("admin.tickets")}</h2>
                {data.tickets.length === 0 ? (
                  <p className="muted">{t("admin.no_tickets")}</p>
                ) : (
                  <ul className="bar-list">
                    {data.tickets.map((row) => (
                      <li key={`${row.status}-${row.domain}`}>
                        <span>
                          {row.domain} · {t(`tickets.status.${row.status}`)}
                        </span>
                        <span>{row.count}</span>
                      </li>
                    ))}
                  </ul>
                )}
                <p className="muted">{t("admin.tickets_note")}</p>
                <h3>{t("admin.quality")}</h3>
                <ul className="bar-list">
                  {data.data_quality.map((row) => (
                    <li key={row.issue}>
                      <span>{row.issue}</span>
                      <span>{row.count}</span>
                    </li>
                  ))}
                </ul>
              </section>

              <section className="panel wide">
                <h2>{t("admin.staff")}</h2>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>{t("admin.col.id")}</th>
                        <th>{t("admin.col.role")}</th>
                        <th>{t("admin.col.scope")}</th>
                        <th>{t("admin.col.languages")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.staff.map((person) => (
                        <tr key={person.staff_id}>
                          <td>
                            <strong>{person.staff_id}</strong>
                            <div className="muted">{person.name}</div>
                          </td>
                          <td>{person.role}</td>
                          <td>{person.district || person.domains.join(", ") || "–"}</td>
                          <td>{person.languages.join(", ") || "–"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          </>
        ) : null}
      </div>
    </main>
  );
}
