"use client";

import { QueriesTable, useDistrict } from "../../district";
import { useI18n } from "../../i18n";
import { Header, Stat, useSession } from "../../shell";

// All of the district's questions to experts, filterable by status.
export default function OfficerQueriesPage() {
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const { tickets, error } = useDistrict();
  const count = (status: string) => tickets.filter((ticket) => ticket.status === status).length;

  return (
    <main className="wide">
      <div className="card">
        <Header title={t("officer.queries")} subtitle={t("officer.queries_note")} me={me} lang={lang} setLang={setLang} t={t} />
        {error ? <p className="error">{t("common.request_failed")}</p> : null}
        <div className="stats">
          <Stat icon="clock" tone="amber" label={t("tickets.status.open")} value={String(count("open"))} />
          <Stat icon="chat" tone="violet" label={t("tickets.status.answered")} value={String(count("answered"))} />
          <Stat icon="check" tone="green" label={t("tickets.status.resolved")} value={String(count("resolved"))} />
        </div>
        <section className="panel">
          <QueriesTable tickets={tickets} t={t} />
        </section>
      </div>
    </main>
  );
}
