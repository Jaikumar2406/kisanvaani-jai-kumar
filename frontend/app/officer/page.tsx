"use client";

// Field officer dashboard: the officer's own district only (RLS). Farmers per
// village, the district's top crop with its mandi price and tomorrow's weather,
// the district's questions to experts, trends and areas, and quick actions.

import Link from "next/link";

import { DOMAIN_COLOURS, Donut, LineChart, ago, lastDays } from "../charts";
import DistrictMap from "../district-map";
import { QueriesTable, useDistrict } from "../district";
import { rupees, useJson } from "../farmer";
import { Icon } from "../icons";
import { useI18n } from "../i18n";
import { Header, Stat, useSession } from "../shell";

type Day = { date: string; rain_probability_pct: number; temp_min_c: number; temp_max_c: number };
type Price = { mandi: string; commodity: string; modal_price: number; date: string };

export default function OfficerDashboard() {
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const { farmers, tickets, error } = useDistrict();
  const weather = useJson<{ forecast: Day[] }>("/api/me/weather");
  const prices = useJson<{ records: Price[] }>("/api/me/prices");

  const open = tickets.filter((ticket) => ticket.status === "open").length;
  const closedShare = tickets.length ? Math.round(((tickets.length - open) / tickets.length) * 100) : 0;

  // Key stats from the district's own farmers and feeds.
  const cropCounts = farmers.reduce<Record<string, number>>((counts, farmer) => {
    for (const crop of farmer.crops || []) counts[crop] = (counts[crop] || 0) + 1;
    return counts;
  }, {});
  const topCrop = Object.entries(cropCounts).sort((a, b) => b[1] - a[1])[0]?.[0];
  const district = me?.district || "";
  const cropPrices = (prices?.records || []).filter((record) => record.commodity === topCrop);
  const price = cropPrices.find((record) => record.mandi === district) || cropPrices[0];
  const tomorrow = weather?.forecast?.[0];

  const villages = Object.entries(
    farmers.reduce<Record<string, number>>((counts, farmer) => {
      counts[farmer.village] = (counts[farmer.village] || 0) + 1;
      return counts;
    }, {}),
  ).sort((a, b) => b[1] - a[1]);
  const mostInVillage = Math.max(1, ...villages.map(([, count]) => count));

  const days = lastDays(14);
  const askedPerDay = days.map((day) => tickets.filter((ticket) => ticket.created_at.slice(0, 10) === day).length);
  const closedPerDay = days.map(
    (day) =>
      tickets.filter((ticket) => ticket.status !== "open" && (ticket.updated_at || "").slice(0, 10) === day).length,
  );
  const areas = Object.entries(
    tickets.reduce<Record<string, number>>((counts, ticket) => {
      counts[ticket.domain] = (counts[ticket.domain] || 0) + 1;
      return counts;
    }, {}),
  )
    .sort((a, b) => b[1] - a[1])
    .map(([name, value]) => ({ name, value, colour: DOMAIN_COLOURS[name] || "#adb5bd" }));
  const recent = [...tickets]
    .sort((a, b) => (b.updated_at || b.created_at).localeCompare(a.updated_at || a.created_at))
    .slice(0, 4);

  return (
    <main className="wide">
      <div className="card">
        <Header
          greet
          title={t("officer.welcome")}
          subtitle={t("officer.welcome_note", { district })}
          me={me}
          lang={lang}
          setLang={setLang}
          t={t}
        />
        {error ? <p className="error">{t("common.request_failed")}</p> : null}

        <div className="stats">
          <Stat icon="users" tone="green" label={t("officer.stat.farmers")} value={String(farmers.length)} note={district} />
          <Stat icon="chat" tone="violet" label={t("officer.stat.queries")} value={String(tickets.length)} />
          <Stat icon="clock" tone="amber" label={t("officer.stat.open")} value={String(open)} />
          <Stat icon="check" tone="gold" label={t("officer.stat.done")} value={`${closedShare}%`} />
        </div>

        <div className="expert-grid">
          <section className="panel">
            <h2>{t("officer.overview")}</h2>
            <div className="overview">
              <div>
                <DistrictMap
                  district={district}
                  villages={villages}
                  label={(village, count) => t("officer.map_label", { village, n: count })}
                />
                <p className="map-note">{t("officer.map_note")}</p>
                <h3>{t("officer.villages")}</h3>
                <ul className="village-bars">
                  {villages.map(([village, count]) => (
                    <li key={village}>
                      <span>{village}</span>
                      <i style={{ width: `${(count / mostInVillage) * 100}%` }} />
                      <strong>{count}</strong>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="key-stats">
                <h3>{t("officer.key_stats")}</h3>
                <div className="key-stat">
                  <span className="stat-icon tone-green-bg">
                    <Icon name="leaf" />
                  </span>
                  <div>
                    <span>{t("officer.top_crop")}</span>
                    <strong>{topCrop ? t(`crop.${topCrop}`) : "–"}</strong>
                  </div>
                </div>
                <div className="key-stat">
                  <span className="stat-icon tone-gold-bg">
                    <Icon name="trend" />
                  </span>
                  <div>
                    <span>{t("officer.mandi_price", { mandi: price?.mandi || district })}</span>
                    <strong>{price ? `${rupees(price.modal_price)}/${t("dash.quintal")}` : "–"}</strong>
                    {price ? <em>{t("ask.as_of", { date: price.date })}</em> : null}
                  </div>
                </div>
                <div className="key-stat">
                  <span className="stat-icon tone-violet-bg">
                    <Icon name={tomorrow && tomorrow.rain_probability_pct >= 40 ? "rain" : "sun"} />
                  </span>
                  <div>
                    <span>{t("dash.stat.rain")}</span>
                    <strong>
                      {tomorrow
                        ? `${tomorrow.rain_probability_pct}% · ${tomorrow.temp_min_c}–${tomorrow.temp_max_c} °C`
                        : "–"}
                    </strong>
                    {tomorrow ? <em>{tomorrow.date}</em> : null}
                  </div>
                </div>
              </div>
            </div>
          </section>

          <section className="panel">
            <div className="panel-head">
              <h2>{t("officer.queries")}</h2>
              <Link href="/officer/queries">{t("expert.view_all")} →</Link>
            </div>
            <QueriesTable tickets={tickets} t={t} limit={4} />
          </section>

          <section className="panel">
            <h2>{t("officer.analytics")}</h2>
            <div className="analytics">
              <div>
                <h3>{t("officer.trend_title")}</h3>
                <div className="legend">
                  <span>
                    <i style={{ background: "#1c7ed6" }} /> {t("expert.legend.asked")}
                  </span>
                  <span>
                    <i style={{ background: "#2f9e44" }} /> {t("officer.closed")}
                  </span>
                </div>
                <LineChart
                  days={days}
                  series={[
                    { colour: "#1c7ed6", values: askedPerDay },
                    { colour: "#2f9e44", values: closedPerDay },
                  ]}
                />
              </div>
              <div>
                <h3>{t("expert.categories")}</h3>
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
              </div>
            </div>
          </section>

          <div className="side-stack">
            <section className="panel">
              <h2>{t("officer.recent")}</h2>
              <ul className="timeline">
                {recent.map((ticket) => (
                  <li key={ticket.ticket_ref} className={`status-${ticket.status}`}>
                    <span className="muted-cell">{ago(ticket.updated_at || ticket.created_at, t)}</span>
                    <span>
                      <strong>{ticket.ticket_ref}</strong> · {ticket.farmer_id} · {t(`tickets.status.${ticket.status}`)}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
            <section className="panel">
              <h2>{t("officer.quick")}</h2>
              <div className="quick-actions">
                <Link href="/ask">
                  <Icon name="mic" /> {t("officer.action.voice")}
                </Link>
                <Link href="/knowledge">
                  <Icon name="doc" /> {t("officer.action.search")}
                </Link>
                <Link href="/officer/farmers">
                  <Icon name="users" /> {t("officer.action.farmers")}
                </Link>
                <Link href="/officer/queries">
                  <Icon name="ticket" /> {t("officer.action.queries")}
                </Link>
              </div>
            </section>
          </div>
        </div>
      </div>
    </main>
  );
}
