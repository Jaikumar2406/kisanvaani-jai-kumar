"use client";

import { useRouter } from "next/navigation";

import { useJson } from "../farmer";
import { Icon } from "../icons";
import { useI18n } from "../i18n";
import { Header, Records, RecordsView, Stat, useSession } from "../shell";

type Scheme = { scheme_id: string; name: string; domain: string; current_document: string; states: string };

// Government and cooperative schemes: what exists (with its current circular)
// and the farmer's own applications. Eligibility is asked, not guessed.
export default function SchemesPage() {
  const router = useRouter();
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const list = useJson<{ schemes: Scheme[] }>("/api/schemes");
  const records = useJson<{ records: Records }>("/api/me/records");
  const applications = records?.records.subsidies || [];
  const ask = (question: string) => router.push(`/ask?q=${encodeURIComponent(question)}`);

  return (
    <main className="wide">
      <div className="card">
        <Header title={t("schemes.title")} subtitle={t("schemes.note")} me={me} lang={lang} setLang={setLang} t={t} />
        <div className="stats">
          <Stat icon="doc" tone="green" label={t("schemes.stat.available")} value={String(list?.schemes.length ?? "–")} />
          <Stat icon="records" tone="violet" label={t("schemes.stat.applied")} value={String(applications.length)} />
        </div>
        <div className="dash-grid">
          <section className="panel">
            <h2>{t("schemes.available")}</h2>
            {list === undefined ? <p className="muted">{t("common.loading")}</p> : null}
            <ul className="scheme-list">
              {(list?.schemes || []).map((scheme) => (
                <li key={scheme.scheme_id}>
                  <span className="scheme-icon">
                    <Icon name={scheme.domain === "finance" ? "wallet" : "leaf"} size={20} />
                  </span>
                  <div>
                    <strong>{scheme.name}</strong>
                    <div className="muted">
                      {scheme.scheme_id} · {t("schemes.circular")}: {scheme.current_document}
                    </div>
                    <button
                      type="button"
                      className="secondary small"
                      onClick={() => ask(t("schemes.q", { name: scheme.name }))}
                    >
                      {t("schemes.ask")}
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </section>
          <section className="panel">
            <h2>{t("schemes.mine")}</h2>
            {records ? (
              <RecordsView records={records.records} t={t} kinds={["subsidies"]} onAsk={ask} />
            ) : (
              <p className="muted">{t("common.loading")}</p>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}
