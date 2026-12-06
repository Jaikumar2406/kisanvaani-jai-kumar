"use client";

import { useEffect, useState } from "react";

import { Assistant, MyTickets, useTickets } from "../assistant";
import { useI18n } from "../i18n";
import { Header, useSession } from "../shell";

// The full-page assistant. Farmers also have it on their dashboard.
export default function AskPage() {
  const { lang, setLang, applyProfile, t, list } = useI18n();
  const me = useSession(applyProfile);
  const { tickets, reload } = useTickets();
  const [prefill, setPrefill] = useState<string | undefined>();

  useEffect(() => {
    // "Ask about this" on the records page arrives as ?q=...
    setPrefill(new URLSearchParams(window.location.search).get("q") || undefined);
  }, []);

  return (
    <main>
      <div className="card">
        <Header title={t("app.title")} me={me} lang={lang} setLang={setLang} t={t} />
        <p className="muted">{t("app.tagline")}</p>
        <Assistant t={t} lang={lang} samples={list("ask.samples")} prefill={prefill} onTicket={reload} />
        {me?.role === "farmer" ? (
          <section className="tickets">
            <h2>{t("tickets.title")}</h2>
            <MyTickets tickets={tickets} t={t} />
          </section>
        ) : null}
      </div>
    </main>
  );
}
