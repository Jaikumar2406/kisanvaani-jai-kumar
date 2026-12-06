"use client";

// Farmer dashboard: the assistant, the district's weather and the latest mandi
// prices for the farmer's crops, order tracking, money records and the status
// of questions sent to an expert. Every number is shown as the table or feed
// gives it, with its date; advice (spray or not, sell or not) stays with the
// assistant, which checks it for safety.

import { useEffect, useState } from "react";

import { Assistant, MyTickets, useTickets } from "../assistant";
import { useI18n } from "../i18n";
import { Header, Records, RecordsView, T, useSession } from "../shell";

type Day = {
  date: string;
  rain_probability_pct: number;
  rain_mm: number;
  temp_min_c: number;
  temp_max_c: number;
  humidity_pct: number;
  wind_kmph: number;
};

type Price = {
  date: string;
  mandi: string;
  commodity: string;
  min_price: number;
  max_price: number;
  modal_price: number;
  stale: boolean;
};

type Profile = { district: string; village: string; crops: string[] };

const ORDER_STEPS = ["placed", "packed", "dispatched", "delivered"];
const MONEY_KINDS = ["loans", "ledger", "claims", "subsidies"];

function rupees(value: unknown): string {
  const number = Number(value);
  return Number.isFinite(number) ? `₹${number.toLocaleString("en-IN")}` : "";
}

function useJson<Data>(url: string): Data | null | undefined {
  // undefined while loading, null when not available.
  const [data, setData] = useState<Data | null | undefined>(undefined);
  useEffect(() => {
    fetch(url)
      .then((response) => (response.ok ? response.json() : null))
      .then((value) => setData(value as Data | null))
      .catch(() => setData(null));
  }, [url]);
  return data;
}

function Panel({ title, children, wide }: { title: string; children: React.ReactNode; wide?: boolean }) {
  return (
    <section className={wide ? "panel wide" : "panel"}>
      <h2>{title}</h2>
      {children}
    </section>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="stat">
      <span className="stat-label">{label}</span>
      <strong className="stat-value">{value}</strong>
      {note ? <span className="stat-note">{note}</span> : null}
    </div>
  );
}

function Weather({ days, t, onAsk }: { days: Day[]; t: T; onAsk: (question: string) => void }) {
  return (
    <>
      <div className="weather-days">
        {days.slice(0, 5).map((day) => (
          <div className="weather-day" key={day.date}>
            <span className="muted">{day.date}</span>
            <strong>{t("dash.rain", { value: day.rain_probability_pct })}</strong>
            <span>
              {day.temp_min_c}–{day.temp_max_c} °C
            </span>
            <span className="muted">{t("dash.wind", { value: day.wind_kmph })}</span>
          </div>
        ))}
      </div>
      <button type="button" className="secondary small" onClick={() => onAsk(t("dash.q.spray"))}>
        {t("dash.ask_spray")}
      </button>
    </>
  );
}

function Prices({ prices, crops, district, t, onAsk }: {
  prices: Price[];
  crops: string[];
  district: string;
  t: T;
  onAsk: (question: string) => void;
}) {
  // The farmer's crops, their own district's mandi first.
  const mine = prices
    .filter((price) => crops.includes(price.commodity))
    .sort((a, b) => Number(b.mandi === district) - Number(a.mandi === district) || a.commodity.localeCompare(b.commodity));
  if (mine.length === 0) return <p className="muted">{t("dash.no_prices")}</p>;
  return (
    <>
      <ul className="price-list">
        {mine.map((price) => (
          <li key={`${price.mandi}-${price.commodity}`}>
            <div>
              <strong>{t(`crop.${price.commodity}`)}</strong>
              <span className="muted"> · {price.mandi}</span>
            </div>
            <div className="price-value">
              {rupees(price.modal_price)}
              <span className="muted"> /{t("dash.quintal")}</span>
            </div>
            <div className="muted price-meta">
              {rupees(price.min_price)}–{rupees(price.max_price)} · {t("ask.as_of", { date: price.date })}
              {price.stale ? <span className="status-pill status-stale">{t("dash.stale")}</span> : null}
            </div>
          </li>
        ))}
      </ul>
      <button
        type="button"
        className="secondary small"
        onClick={() => onAsk(t("dash.q.price", { crop: t(`crop.${mine[0].commodity}`), mandi: mine[0].mandi }))}
      >
        {t("dash.ask_price")}
      </button>
    </>
  );
}

function OrderTracking({ orders, t }: { orders: Records[string]; t: T }) {
  if (orders.length === 0) return <p className="muted">{t("records.empty")}</p>;
  return (
    <ul className="order-list">
      {orders.map((order) => {
        const status = String(order.status);
        const reached = ORDER_STEPS.indexOf(status);
        return (
          <li key={String(order.order_id)}>
            <div className="row" style={{ justifyContent: "space-between" }}>
              <strong>{String(order.item_name)}</strong>
              <span className={`status-pill status-${status}`}>{t(`order.${status}`)}</span>
            </div>
            <div className="muted">
              {String(order.order_id)} · {rupees(order.amount_rs)} · {t("field.ordered_on")} {String(order.ordered_on)}
            </div>
            {status === "cancelled" ? null : (
              <ol className="steps" aria-label={t("dash.tracking")}>
                {ORDER_STEPS.map((step, index) => (
                  <li key={step} className={index <= reached ? "done" : ""}>
                    {t(`order.${step}`)}
                  </li>
                ))}
              </ol>
            )}
            <div className="muted">
              {order.delivered_on
                ? `${t("field.delivered_on")}: ${String(order.delivered_on)}`
                : order.expected_delivery
                  ? `${t("field.expected_delivery")}: ${String(order.expected_delivery)}`
                  : ""}
            </div>
            {order.delay_reason ? <div className="warn">{String(order.delay_reason)}</div> : null}
          </li>
        );
      })}
    </ul>
  );
}

export default function DashboardPage() {
  const { lang, setLang, applyProfile, t, list } = useI18n();
  const me = useSession(applyProfile);
  const profile = useJson<Profile>("/api/me/profile");
  const records = useJson<{ records: Records }>("/api/me/records");
  const weather = useJson<{ forecast: Day[] }>("/api/me/weather");
  const prices = useJson<{ records: Price[] }>("/api/me/prices");
  const { tickets, reload } = useTickets();
  const [prefill, setPrefill] = useState<string | undefined>();

  function ask(question: string) {
    setPrefill(question);
    document.getElementById("assistant")?.scrollIntoView({ behavior: "smooth" });
  }

  const data = records?.records;
  const orders = data?.orders || [];
  const loans = (data?.loans || []).filter((loan) => loan.next_due_date);
  const nextLoan = [...loans].sort((a, b) => String(a.next_due_date).localeCompare(String(b.next_due_date)))[0];
  const moving = orders.filter((order) => !["delivered", "cancelled"].includes(String(order.status))).length;
  const waiting = tickets.filter((ticket) => ticket.status === "open").length;
  const tomorrow = weather?.forecast?.[0];

  return (
    <main className="wide">
      <div className="card">
        <Header title={t("dash.title")} me={me} lang={lang} setLang={setLang} t={t} />

        <div className="stats">
          <Stat
            label={t("dash.stat.rain")}
            value={tomorrow ? `${tomorrow.rain_probability_pct}%` : "–"}
            note={tomorrow ? tomorrow.date : undefined}
          />
          <Stat
            label={t("dash.stat.loan")}
            value={nextLoan ? rupees(nextLoan.next_due_amount_rs) : "–"}
            note={
              nextLoan
                ? `${String(nextLoan.next_due_date)}${nextLoan.status === "overdue" ? ` · ${t("dash.overdue")}` : ""}`
                : t("dash.none")
            }
          />
          <Stat label={t("dash.stat.orders")} value={String(moving)} />
          <Stat label={t("dash.stat.tickets")} value={String(waiting)} />
        </div>

        <div className="dash-grid">
          <Panel title={t("dash.assistant")} wide>
            <div id="assistant">
              <Assistant t={t} lang={lang} samples={list("ask.samples")} prefill={prefill} onTicket={reload} />
            </div>
          </Panel>

          <Panel title={t("dash.weather", { district: profile?.district || me?.district || "" })}>
            {weather === undefined ? (
              <p className="muted">{t("common.loading")}</p>
            ) : weather?.forecast ? (
              <Weather days={weather.forecast} t={t} onAsk={ask} />
            ) : (
              <p className="muted">{t("dash.no_weather")}</p>
            )}
          </Panel>

          <Panel title={t("dash.prices")}>
            {prices === undefined || profile === undefined ? (
              <p className="muted">{t("common.loading")}</p>
            ) : (
              <Prices
                prices={prices?.records || []}
                crops={profile?.crops || []}
                district={profile?.district || ""}
                t={t}
                onAsk={ask}
              />
            )}
          </Panel>

          <Panel title={t("dash.orders")}>
            {data ? <OrderTracking orders={orders} t={t} /> : <p className="muted">{t("common.loading")}</p>}
          </Panel>

          <Panel title={t("dash.tickets")}>
            <MyTickets tickets={tickets} t={t} />
          </Panel>

          <Panel title={t("dash.money")} wide>
            {data ? (
              <RecordsView records={data} t={t} kinds={MONEY_KINDS} onAsk={ask} />
            ) : (
              <p className="muted">{t("common.loading")}</p>
            )}
          </Panel>
        </div>
      </div>
    </main>
  );
}
