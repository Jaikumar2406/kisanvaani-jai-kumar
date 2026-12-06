"use client";

// Admin dashboard (P43): staff accounts, document versions, safety events, the
// audit log, ticket counts and system health. Read-only, and with no farmer
// records at all: the database returns none to the admin role, and tickets
// arrive only as counts.

import { useEffect, useState } from "react";

import { DOMAIN_COLOURS, Donut } from "../charts";
import { DistrictsMap } from "../district-map";
import { Icon } from "../icons";
import { useI18n } from "../i18n";
import { Header, Stat, useSession } from "../shell";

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
  districts: { district: string; farmers: number; tickets: number; open_tickets: number }[];
  audit: {
    recent: { ts: string; actor_id: string; role: string; action: string; resource: string | null }[];
    by_action: { action: string; count: number }[];
  };
};

type Health = { status: string; postgres?: string; redis?: string };

const TABS = ["documents", "safety", "audit", "staff"] as const;

function sum(rows: { count: number }[]): number {
  return rows.reduce((total, row) => total + row.count, 0);
}

export default function AdminPage() {
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const [data, setData] = useState<Overview | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]>("documents");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/admin/overview")
      .then((response) => (response.ok ? response.json() : Promise.reject(response.status)))
      .then((value) => setData(value as Overview))
      .catch((status) => setError(status === 403 ? t("admin.forbidden") : t("common.request_failed")));
    fetch("/api/health")
      .then((response) => response.json())
      .then((value) => setHealth(value as Health))
      .catch(() => setHealth({ status: "down" }));
    // Load once.
  }, []);

  const openTickets = data ? sum(data.tickets.filter((row) => row.status === "open")) : 0;
  const areaParts = Object.entries(
    (data?.tickets || []).reduce<Record<string, number>>((counts, row) => {
      counts[row.domain] = (counts[row.domain] || 0) + row.count;
      return counts;
    }, {}),
  )
    .sort((a, b) => b[1] - a[1])
    .map(([name, value]) => ({ name, value, colour: DOMAIN_COLOURS[name] || "#adb5bd" }));
  const checks = [
    { name: t("admin.health.gateway"), ok: health?.status === "ok" },
    { name: t("admin.health.postgres"), ok: health?.postgres === "ok" },
    { name: t("admin.health.redis"), ok: health?.redis === "ok" },
    { name: t("admin.health.documents"), ok: Boolean(data && data.documents.some((doc) => doc.is_current)) },
    { name: t("admin.health.safety"), ok: Boolean(data) },
  ];

  return (
    <main className="wide">
      <div className="card">
        <Header greet title={t("admin.welcome")} subtitle={t("admin.note")} me={me} lang={lang} setLang={setLang} t={t} />
        {error ? <p className="error">{error}</p> : null}
        {!data && !error ? <p className="muted">{t("common.loading")}</p> : null}
        {data ? (
          <>
            <div className="stats">
              <Stat icon="users" tone="violet" label={t("admin.stat.staff")} value={String(data.staff.length)} />
              <Stat
                icon="doc"
                tone="green"
                label={t("admin.stat.documents")}
                value={`${data.documents.filter((doc) => doc.is_current).length}/${data.documents.length}`}
                note={t("admin.current")}
              />
              <Stat icon="shield" tone="amber" label={t("admin.stat.events")} value={String(sum(data.safety_events.by_rule))} />
              <Stat icon="ticket" tone="gold" label={t("admin.stat.open_tickets")} value={String(openTickets)} />
            </div>

            <div className="expert-grid">
              <section className="panel">
                <h2>{t("admin.map_title")}</h2>
                <DistrictsMap
                  rows={data.districts}
                  label={(row) => t("admin.map_label", { district: row.district, open: row.open_tickets })}
                />
                <p className="map-note">{t("admin.map_note")}</p>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>{t("settings.district")}</th>
                        <th>{t("admin.col.farmers")}</th>
                        <th>{t("admin.col.tickets")}</th>
                        <th>{t("tickets.status.open")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.districts.map((row) => (
                        <tr key={row.district}>
                          <td>
                            <strong>{row.district}</strong>
                          </td>
                          <td>{row.farmers}</td>
                          <td>{row.tickets}</td>
                          <td>
                            <span className={row.open_tickets ? "status-pill status-open" : "status-pill status-delivered"}>
                              {row.open_tickets}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <div className="side-stack">
                <section className="panel">
                  <h2>{t("admin.tab.health")}</h2>
                  <ul className="health-list">
                    {checks.map((check) => (
                      <li key={check.name} className={check.ok ? "ok" : "bad"}>
                        <Icon name={check.ok ? "check" : "pulse"} />
                        {check.name}
                        <span className={check.ok ? "status-pill status-delivered" : "status-pill status-cancelled"}>
                          {check.ok ? t("admin.health.ok") : t("admin.health.down")}
                        </span>
                      </li>
                    ))}
                  </ul>
                </section>

                <section className="panel">
                  <h2>{t("admin.tickets")}</h2>
                  <div className="donut-row">
                    <Donut parts={areaParts} total={sum(data.tickets)} label={t("expert.total_short")} />
                    <ul className="donut-legend">
                      {areaParts.map((part) => (
                        <li key={part.name}>
                          <i style={{ background: part.colour }} />
                          {part.name}
                          <strong>{part.value}</strong>
                        </li>
                      ))}
                    </ul>
                  </div>
                </section>
              </div>

              <section className="panel">
                <h2>{t("admin.events")}</h2>
                {data.safety_events.by_rule.length === 0 ? (
                  <p className="muted">{t("admin.no_events")}</p>
                ) : (
                  <ul className="village-bars">
                    {data.safety_events.by_rule.slice(0, 8).map((row) => (
                      <li key={`${row.rule_id}-${row.verdict}`}>
                        <span>
                          <strong>{row.rule_id}</strong> · {row.verdict}
                        </span>
                        <i
                          className="bar-amber"
                          style={{ width: `${(row.count / Math.max(...data.safety_events.by_rule.map((item) => item.count))) * 100}%` }}
                        />
                        <strong>{row.count}</strong>
                      </li>
                    ))}
                  </ul>
                )}
                <p className="muted">{t("admin.events_note")}</p>
              </section>

              <section className="panel">
                <h2>{t("admin.audit")}</h2>
                <ul className="timeline">
                  {data.audit.recent.slice(0, 5).map((row, index) => (
                    <li key={index} className={row.action.startsWith("auth") ? "status-answered" : "status-open"}>
                      <span className="muted-cell">{row.ts.slice(11, 16)}</span>
                      <span>
                        <strong>{row.actor_id}</strong> · {row.action} · {row.resource || "–"}
                      </span>
                    </li>
                  ))}
                </ul>
              </section>
            </div>

            <div className="tabs underline" role="tablist">
              {TABS.map((name) => (
                <button
                  key={name}
                  type="button"
                  role="tab"
                  aria-selected={tab === name}
                  className={tab === name ? "tab active" : "tab"}
                  onClick={() => setTab(name)}
                >
                  {t(`admin.tab.${name}`)}
                </button>
              ))}
            </div>

            {tab === "documents" ? (
              <section className="panel">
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
                            <div className="muted">
                              {doc.doc_id} · {doc.format}
                            </div>
                          </td>
                          <td>{doc.domain}</td>
                          <td>{doc.language}</td>
                          <td>v{doc.version}</td>
                          <td>{doc.effective_from || "–"}</td>
                          <td>
                            {doc.is_current ? (
                              <span className="status-pill status-delivered">{t("admin.current")}</span>
                            ) : (
                              <span className="status-pill status-stale">{t("admin.superseded", { by: doc.superseded_by || "" })}</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            ) : null}

            {tab === "safety" ? (
              <div className="dash-grid">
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
                            <span className="muted">{event.created_at.slice(0, 16).replace("T", " ")}</span> {event.stage} ·{" "}
                            {event.rule_id || "–"} · {event.verdict} · {event.language || "–"}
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
              </div>
            ) : null}

            {tab === "audit" ? (
              <section className="panel">
                <h2>{t("admin.audit")}</h2>
                <p className="muted">{t("admin.audit_note")}</p>
                {data.audit.by_action.length > 0 ? (
                  <div className="samples" style={{ marginBottom: 12 }}>
                    {data.audit.by_action.map((row) => (
                      <span className="status-pill" key={row.action}>
                        {row.action} · {row.count}
                      </span>
                    ))}
                  </div>
                ) : null}
                {data.audit.recent.length === 0 ? (
                  <p className="muted">{t("admin.no_audit")}</p>
                ) : (
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>{t("admin.col.time")}</th>
                          <th>{t("admin.col.actor")}</th>
                          <th>{t("admin.col.action")}</th>
                          <th>{t("admin.col.resource")}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.audit.recent.slice(0, 20).map((row, index) => (
                          <tr key={index}>
                            <td>{row.ts.slice(0, 19).replace("T", " ")}</td>
                            <td>
                              <strong>{row.actor_id}</strong>
                              <div className="muted">{row.role}</div>
                            </td>
                            <td>{row.action}</td>
                            <td>{row.resource || "–"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            ) : null}

            {tab === "staff" ? (
              <section className="panel">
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
                          <td>
                            <span className="status-pill">{person.role}</span>
                          </td>
                          <td>{person.district || person.domains.join(", ") || "–"}</td>
                          <td>{person.languages.join(", ") || "–"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            ) : null}

          </>
        ) : null}
      </div>
    </main>
  );
}
