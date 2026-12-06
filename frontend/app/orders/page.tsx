"use client";

import { useRouter } from "next/navigation";

import { OrderTracking, rupees, useJson } from "../farmer";
import { useI18n } from "../i18n";
import { Header, Records, RecordsView, Stat, useSession } from "../shell";

// My orders: every order with its progress, and cold-storage bookings.
export default function OrdersPage() {
  const router = useRouter();
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const records = useJson<{ records: Records }>("/api/me/records");
  const orders = records?.records.orders || [];
  const moving = orders.filter((order) => !["delivered", "cancelled"].includes(String(order.status)));
  const delivered = orders.filter((order) => order.status === "delivered");
  const spent = orders.reduce((total, order) => total + (Number(order.amount_rs) || 0), 0);
  const ask = (question: string) => router.push(`/ask?q=${encodeURIComponent(question)}`);

  return (
    <main className="wide">
      <div className="card">
        <Header title={t("orders.title")} subtitle={t("orders.note")} me={me} lang={lang} setLang={setLang} t={t} />
        <div className="stats">
          <Stat icon="orders" tone="green" label={t("orders.stat.all")} value={String(orders.length)} />
          <Stat icon="trend" tone="amber" label={t("dash.stat.orders")} value={String(moving.length)} />
          <Stat icon="check" tone="violet" label={t("order.delivered")} value={String(delivered.length)} />
          <Stat icon="wallet" tone="gold" label={t("orders.stat.spent")} value={rupees(spent)} />
        </div>
        <div className="dash-grid">
          <section className="panel">
            <h2>{t("dash.orders")}</h2>
            {records === undefined ? <p className="muted">{t("common.loading")}</p> : <OrderTracking orders={orders} t={t} />}
            {moving[0] ? (
              <button
                type="button"
                className="secondary small"
                onClick={() => ask(t("records.q.orders", { id: String(moving[0].order_id) }))}
              >
                {t("orders.ask")}
              </button>
            ) : null}
          </section>
          <section className="panel">
            <h2>{t("records.tab.bookings")}</h2>
            {records ? (
              <RecordsView records={records.records} t={t} kinds={["bookings"]} onAsk={ask} />
            ) : (
              <p className="muted">{t("common.loading")}</p>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}
