"use client";

import Link from "next/link";

import { MyTickets, useTickets } from "../assistant";
import { Icon } from "../icons";
import { useI18n } from "../i18n";
import { Header, Stat, useSession } from "../shell";

// Expert tickets: questions handed to a person, their status and the replies
// (which can be played aloud in the farmer's language).
export default function TicketsPage() {
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const { tickets } = useTickets();
  const count = (status: string) => tickets.filter((ticket) => ticket.status === status).length;

  return (
    <main className="wide">
      <div className="card">
        <Header title={t("tickets.page")} subtitle={t("tickets.page_note")} me={me} lang={lang} setLang={setLang} t={t} />
        <div className="stats">
          <Stat icon="clock" tone="amber" label={t("tickets.status.open")} value={String(count("open"))} />
          <Stat icon="chat" tone="violet" label={t("tickets.status.answered")} value={String(count("answered"))} />
          <Stat icon="check" tone="green" label={t("tickets.status.resolved")} value={String(count("resolved"))} />
        </div>
        <section className="panel">
          <h2>{t("tickets.title")}</h2>
          <MyTickets tickets={tickets} t={t} />
          <Link className="link-button" href="/ask">
            <Icon name="mic" /> {t("tickets.new")}
          </Link>
        </section>
      </div>
    </main>
  );
}
