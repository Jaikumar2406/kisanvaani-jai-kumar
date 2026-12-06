"use client";

// Farmer dashboard: the assistant, the district's weather and the latest mandi
// prices for the farmer's crops, order tracking, money records and the status
// of questions sent to an expert. Every number is shown as the table or feed
// gives it, with its date; advice (spray or not, sell or not) stays with the
// assistant, which checks it for safety.

import { useState } from "react";

import { Assistant, MyTickets, useTickets } from "../assistant";
import { useI18n } from "../i18n";
import { OrderTracking, rupees, useJson } from "../farmer";
import { Header, Records, RecordsView, Stat, T, useSession } from "../shell";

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

const MONEY_KINDS = ["loans", "ledger", "claims", "subsidies"];

function Panel({ title, children, wide }: { title: string; children: React.ReactNode; wide?: boolean }) {
  return (
    <section className={wide ? "panel wide" : "panel"}>
      <h2>{title}</h2>
      {children}
    </section>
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
        <Header
          greet
          title={t("dash.welcome")}
          subtitle={t("dash.welcome_note", { id: me?.user_id || "", district: profile?.district || me?.district || "" })}
          me={me}
          lang={lang}
          setLang={setLang}
          t={t}
        />

        <div className="stats">
          <Stat
            icon={tomorrow && tomorrow.rain_probability_pct >= 40 ? "rain" : "sun"}
            tone="amber"
            label={t("dash.stat.rain")}
            value={tomorrow ? `${tomorrow.rain_probability_pct}%` : "–"}
            note={tomorrow ? tomorrow.date : undefined}
          />
          <Stat
            icon="wallet"
            tone="gold"
            label={t("dash.stat.loan")}
            value={nextLoan ? rupees(nextLoan.next_due_amount_rs) : "–"}
            note={
              nextLoan
                ? `${String(nextLoan.next_due_date)}${nextLoan.status === "overdue" ? ` · ${t("dash.overdue")}` : ""}`
                : t("dash.none")
            }
          />
          <Stat icon="orders" tone="green" label={t("dash.stat.orders")} value={String(moving)} />
          <Stat icon="ticket" tone="violet" label={t("dash.stat.tickets")} value={String(waiting)} />
        </div>

        <div className="dash-grid">
          <Panel title={t("dash.orders")}>
            {data ? <OrderTracking orders={orders} t={t} /> : <p className="muted">{t("common.loading")}</p>}
          </Panel>

          <section className="panel assistant-panel" id="assistant">
            <Assistant t={t} lang={lang} samples={list("ask.samples")} prefill={prefill} onTicket={reload} compact />
          </section>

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
