"use client";

// Pieces shared by the farmer's pages: amounts in rupees, a small JSON loader,
// and order tracking with the check-circle progress line.

import { useEffect, useState } from "react";

import { Records, T } from "./shell";

export const ORDER_STEPS = ["placed", "packed", "dispatched", "delivered"];

export function rupees(value: unknown): string {
  const number = Number(value);
  return Number.isFinite(number) ? `₹${number.toLocaleString("en-IN")}` : "";
}

export function useJson<Data>(url: string): Data | null | undefined {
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

export function OrderTracking({ orders, t }: { orders: Records[string]; t: T }) {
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
