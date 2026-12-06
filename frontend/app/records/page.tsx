"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { useI18n } from "../i18n";
import { Header, Records, RecordsView, useSession } from "../shell";

// The farmer's own records (P42): orders, loans, account, claims, bookings and
// subsidies, each with "Ask about this" to pre-fill a question.
export default function RecordsPage() {
  const router = useRouter();
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const [records, setRecords] = useState<Records | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/me/records")
      .then((response) => (response.ok ? response.json() : Promise.reject(response.status)))
      .then((data) => setRecords(data.records as Records))
      .catch(() => setError(t("common.request_failed")));
    // Load once.
  }, []);

  return (
    <main>
      <div className="card">
        <Header title={t("records.title")} me={me} lang={lang} setLang={setLang} t={t} />
        {error ? <p className="error">{error}</p> : null}
        {records ? (
          <RecordsView records={records} t={t} onAsk={(question) => router.push(`/ask?q=${encodeURIComponent(question)}`)} />
        ) : (
          <p className="muted">{t("common.loading")}</p>
        )}
      </div>
    </main>
  );
}
