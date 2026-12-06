"use client";

import { useRouter } from "next/navigation";

import { rupees, useJson } from "../farmer";
import { useI18n } from "../i18n";
import { Header, Records, RecordsView, Stat, useSession } from "../shell";

// Loans and finance: the farmer's own loans, account and insurance claims.
// Figures only; advice about loans stays with an expert (safety rule S08).
export default function FinancePage() {
  const router = useRouter();
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const records = useJson<{ records: Records }>("/api/me/records");
  const loans = records?.records.loans || [];
  const ledger = records?.records.ledger || [];
  const claims = records?.records.claims || [];
  const outstanding = loans.reduce((total, loan) => total + (Number(loan.outstanding_rs) || 0), 0);
  const next = [...loans]
    .filter((loan) => loan.next_due_date)
    .sort((a, b) => String(a.next_due_date).localeCompare(String(b.next_due_date)))[0];
  const balance = ledger[0]?.member_account_balance_rs;
  const openClaims = claims.filter((claim) => !["paid", "rejected"].includes(String(claim.status))).length;
  const ask = (question: string) => router.push(`/ask?q=${encodeURIComponent(question)}`);

  return (
    <main className="wide">
      <div className="card">
        <Header title={t("finance.title")} subtitle={t("finance.note")} me={me} lang={lang} setLang={setLang} t={t} />
        <div className="stats">
          <Stat icon="wallet" tone="gold" label={t("finance.stat.outstanding")} value={rupees(outstanding)} />
          <Stat
            icon="clock"
            tone="amber"
            label={t("dash.stat.loan")}
            value={next ? rupees(next.next_due_amount_rs) : "–"}
            note={
              next
                ? `${String(next.next_due_date)}${next.status === "overdue" ? ` · ${t("dash.overdue")}` : ""}`
                : t("dash.none")
            }
          />
          <Stat
            icon="records"
            tone="green"
            label={t("finance.stat.balance")}
            value={balance !== undefined && balance !== null ? rupees(balance) : "–"}
          />
          <Stat icon="shield" tone="violet" label={t("finance.stat.claims")} value={String(openClaims)} />
        </div>
        <section className="panel">
          <h2>{t("finance.title")}</h2>
          {records ? (
            <RecordsView records={records.records} t={t} kinds={["loans", "ledger", "claims"]} onAsk={ask} />
          ) : (
            <p className="muted">{t("common.loading")}</p>
          )}
          <p className="muted" style={{ marginTop: 14 }}>
            {t("finance.advice")}
          </p>
        </section>
      </div>
    </main>
  );
}
