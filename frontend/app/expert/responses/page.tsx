"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Icon } from "../../icons";
import { useI18n } from "../../i18n";
import { Header, Stat, useSession } from "../../shell";

type Activity = { ts: string; action: string; resource: string | null };

// My responses: this expert's own replies and resolves over 30 days, from the
// audit log (only their own entries can be read).
export default function ExpertResponsesPage() {
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const [activity, setActivity] = useState<Activity[] | null>(null);

  useEffect(() => {
    fetch("/api/expert/activity")
      .then((response) => (response.ok ? response.json() : { activity: [] }))
      .then((data) => setActivity(data.activity as Activity[]))
      .catch(() => setActivity([]));
  }, []);

  const rows = activity || [];
  const replies = rows.filter((row) => row.action === "expert.reply").length;
  const resolves = rows.filter((row) => row.action === "expert.resolve").length;

  return (
    <main className="wide">
      <div className="card">
        <Header title={t("expert.responses_title")} subtitle={t("expert.responses_note")} me={me} lang={lang} setLang={setLang} t={t} />
        <div className="stats">
          <Stat icon="chat" tone="violet" label={t("expert.replies")} value={String(replies)} />
          <Stat icon="check" tone="green" label={t("expert.resolves")} value={String(resolves)} />
        </div>
        <section className="panel">
          <h2>{t("expert.history")}</h2>
          {activity === null ? <p className="muted">{t("common.loading")}</p> : null}
          {activity && rows.length === 0 ? <p className="muted">{t("expert.no_activity")}</p> : null}
          <ul className="recent-list">
            {rows.map((row, index) => (
              <li key={`${row.ts}-${index}`}>
                <Icon name={row.action === "expert.resolve" ? "check" : "chat"} />
                <span>
                  <strong>{row.action === "expert.resolve" ? t("expert.resolves") : t("expert.replies")}</strong> ·{" "}
                  {row.resource}
                </span>
                <span className="muted-cell">{row.ts.slice(0, 16).replace("T", " ")}</span>
              </li>
            ))}
          </ul>
          <Link className="link-button" href="/expert/queue">
            <Icon name="ticket" /> {t("expert.queue")}
          </Link>
        </section>
      </div>
    </main>
  );
}
