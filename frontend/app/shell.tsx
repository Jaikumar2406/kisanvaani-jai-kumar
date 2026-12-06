"use client";

// Shared screen pieces (M9): who is signed in, the header with role-based
// navigation, and the records tabs shown as cards (not wide tables, so they
// work on a 360 px phone).

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Lang, LanguagePicker } from "./i18n";

export type Me = {
  user_id: string;
  role: string;
  district: string | null;
  language: string | null;
};

export type T = (key: string, values?: Record<string, string | number>) => string;

export function useSession(applyProfile: (language: string | null | undefined) => void) {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);

  useEffect(() => {
    fetch("/api/auth/me")
      .then((response) => {
        if (response.status === 401) {
          router.replace("/login");
          return null;
        }
        return response.json();
      })
      .then((data) => {
        if (data) {
          setMe(data as Me);
          applyProfile((data as Me).language);
        }
      })
      .catch(() => setMe(null));
    // Load once; a language change must not refetch the profile.
  }, [router]);

  return me;
}

const NAV: Record<string, { href: string; key: string }[]> = {
  farmer: [
    { href: "/dashboard", key: "nav.dashboard" },
    { href: "/ask", key: "nav.ask" },
    { href: "/records", key: "nav.records" },
  ],
  field_officer: [
    { href: "/ask", key: "nav.ask" },
    { href: "/officer", key: "nav.officer" },
  ],
  expert: [{ href: "/expert", key: "nav.expert" }],
  admin: [{ href: "/admin", key: "nav.admin" }],
};

function Brand() {
  return (
    <Link className="brand" href="/">
      <svg width="24" height="24" viewBox="0 0 32 32" aria-hidden="true">
        <path d="M16 2l12 7v14l-12 7-12-7V9z" fill="currentColor" />
        <path d="M16 8c-4 4-5 9-1 16 1-5 4-9 8-11-3 0-5 1-7 3 0-3 0-5 0-8z" fill="#c6f35c" />
      </svg>
      KisanVaani
    </Link>
  );
}

export function Header({
  title,
  me,
  lang,
  setLang,
  t,
}: {
  title: string;
  me: Me | null;
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: T;
}) {
  const router = useRouter();
  const pathname = usePathname();

  async function logout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.replace("/login");
  }

  return (
    <header className="page-header">
      <div className="appbar">
        <Brand />
        {me ? (
          <nav className="nav">
            {(NAV[me.role] || []).map((item) => (
              <Link key={item.href} href={item.href} className={pathname === item.href ? "active" : undefined}>
                {t(item.key)}
              </Link>
            ))}
          </nav>
        ) : null}
        <div className="appbar-tools">
          <LanguagePicker lang={lang} onChange={setLang} label={t("common.language")} />
          <button type="button" className="ghost" onClick={logout}>
            {t("common.log_out")}
          </button>
        </div>
      </div>
      <div className="page-title">
        <h1>{title}</h1>
        <p className="muted">
          {me ? (
            <>
              <span className="role-badge">{t(`role.${me.role}`)}</span> {me.user_id}
              {me.district ? ` · ${me.district}` : ""}
            </>
          ) : (
            t("common.loading")
          )}
        </p>
      </div>
    </header>
  );
}

export type Records = Record<string, Record<string, string | number | null>[]>;

// Per tab: the record's id column and the fields shown on its card.
export const RECORD_KINDS: { kind: string; id: string; fields: string[] }[] = [
  {
    kind: "orders",
    id: "order_id",
    fields: ["item_name", "status", "amount_rs", "ordered_on", "expected_delivery", "delivered_on", "delay_reason"],
  },
  {
    kind: "loans",
    id: "loan_id",
    fields: ["type", "status", "outstanding_rs", "next_due_date", "next_due_amount_rs", "days_overdue"],
  },
  { kind: "ledger", id: "txn_id", fields: ["date", "type", "amount_rs", "description", "member_account_balance_rs"] },
  {
    kind: "claims",
    id: "claim_id",
    fields: ["crop", "season", "status", "sum_insured_rs", "approved_amount_rs", "paid_on", "rejection_reason"],
  },
  {
    kind: "bookings",
    id: "booking_id",
    fields: ["facility_id", "commodity", "quantity_quintal", "from_date", "to_date", "status", "amount_due_rs"],
  },
  { kind: "subsidies", id: "application_id", fields: ["scheme_id", "status", "area_acres", "subsidy_rs", "applied_on", "note"] },
];

export function RecordsView({
  records,
  t,
  onAsk,
  kinds,
}: {
  records: Records;
  t: T;
  onAsk?: (question: string) => void;
  kinds?: string[];
}) {
  // The dashboard shows a subset (money); the records page shows every kind.
  const specs = kinds ? RECORD_KINDS.filter((kind) => kinds.includes(kind.kind)) : RECORD_KINDS;
  const [tab, setTab] = useState(specs[0].kind);
  const spec = specs.find((kind) => kind.kind === tab) || specs[0];
  const rows = records[spec.kind] || [];

  return (
    <div>
      <div className="tabs" role="tablist">
        {specs.map((kind) => (
          <button
            key={kind.kind}
            type="button"
            role="tab"
            aria-selected={kind.kind === tab}
            className={kind.kind === tab ? "tab active" : "tab"}
            onClick={() => setTab(kind.kind)}
          >
            {t(`records.tab.${kind.kind}`)} ({(records[kind.kind] || []).length})
          </button>
        ))}
      </div>
      {rows.length === 0 ? (
        <p className="muted">{t("records.empty")}</p>
      ) : (
        <div className="cards">
          {rows.map((row) => {
            const id = String(row[spec.id] ?? "");
            return (
              <div className="record-card" key={id}>
                <strong>{id}</strong>
                <dl>
                  {spec.fields
                    .filter((field) => row[field] !== null && row[field] !== undefined && row[field] !== "")
                    .map((field) => (
                      <div key={field}>
                        <dt>{t(`field.${field}`)}</dt>
                        <dd>{String(row[field])}</dd>
                      </div>
                    ))}
                </dl>
                {onAsk ? (
                  <button type="button" className="secondary" onClick={() => onAsk(t(`records.q.${spec.kind}`, { id }))}>
                    {t("records.ask_about")}
                  </button>
                ) : null}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function FarmerCard({ farmer, t }: { farmer: Record<string, unknown>; t: T }) {
  const fields = ["village", "land_acres", "category", "crops", "phone", "preferred_language"];
  return (
    <div className="record-card">
      <strong>
        {String(farmer.farmer_id)} · {String(farmer.name)}
      </strong>
      <dl>
        {fields.map((field) => (
          <div key={field}>
            <dt>{t(`field.${field}`)}</dt>
            <dd>{Array.isArray(farmer[field]) ? (farmer[field] as string[]).join(", ") : String(farmer[field] ?? "")}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
