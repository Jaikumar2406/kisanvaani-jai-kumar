"use client";

// Shared screen pieces (M9): who is signed in, the header with role-based
// navigation, and the records tabs shown as cards (not wide tables, so they
// work on a 360 px phone).

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Icon, Logo } from "./icons";
import { Lang, LanguagePicker } from "./i18n";

export type Me = {
  user_id: string;
  role: string;
  district: string | null;
  language: string | null;
  display_name?: string | null;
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
      .then(async (data) => {
        if (data) {
          // The name the person chose at sign-up (private to them).
          const named = await fetch("/api/me/name")
            .then((response) => (response.ok ? response.json() : {}))
            .catch(() => ({}));
          setMe({ ...(data as Me), display_name: (named as { display_name?: string }).display_name || null });
          applyProfile((data as Me).language);
        }
      })
      .catch(() => setMe(null));
    // Load once; a language change must not refetch the profile.
  }, [router]);

  return me;
}

const SETTINGS = { href: "/settings", key: "nav.settings", icon: "settings" };

const NAV: Record<string, { href: string; key: string; icon: string }[]> = {
  farmer: [
    { href: "/dashboard", key: "nav.dashboard", icon: "dashboard" },
    { href: "/ask", key: "nav.ask", icon: "mic" },
    { href: "/orders", key: "nav.orders", icon: "orders" },
    { href: "/finance", key: "nav.finance", icon: "wallet" },
    { href: "/schemes", key: "nav.schemes", icon: "leaf" },
    { href: "/records", key: "nav.records", icon: "records" },
    { href: "/tickets", key: "nav.tickets", icon: "ticket" },
    SETTINGS,
  ],
  field_officer: [
    { href: "/officer", key: "nav.officer", icon: "dashboard" },
    { href: "/officer/farmers", key: "nav.farmers", icon: "users" },
    { href: "/officer/queries", key: "nav.district_queries", icon: "ticket" },
    { href: "/ask", key: "nav.ask", icon: "mic" },
    { href: "/knowledge", key: "nav.knowledge", icon: "doc" },
    SETTINGS,
  ],
  expert: [
    { href: "/expert", key: "nav.expert", icon: "dashboard" },
    { href: "/expert/queue", key: "nav.queue", icon: "ticket" },
    { href: "/expert/responses", key: "nav.responses", icon: "chat" },
    { href: "/knowledge", key: "nav.knowledge", icon: "doc" },
    SETTINGS,
  ],
  admin: [{ href: "/admin", key: "nav.admin", icon: "shield" }, SETTINGS],
};

// The app shell (sidebar on desktop, bottom tabs on phones) plus the page's title
// row. Every screen renders it first, so the layout lives in one place.
export function Header({
  title,
  subtitle,
  greet,
  me,
  lang,
  setLang,
  t,
}: {
  title: string;
  subtitle?: string;
  greet?: boolean;
  me: Me | null;
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: T;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const items = me ? NAV[me.role] || [] : [];

  async function logout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.replace("/login");
  }

  return (
    <header className="page-header">
      <aside className="sidebar">
        <Link className="sidebar-brand" href="/">
          <Logo />
          KisanVaani
        </Link>
        <nav className="side-nav">
          {items.map((item) => (
            <Link key={item.href} href={item.href} className={pathname === item.href ? "active" : undefined}>
              <Icon name={item.icon} />
              {t(item.key)}
            </Link>
          ))}
        </nav>
        <div className="side-help">
          <Icon name="chat" size={22} />
          <div>
            <strong>{t("shell.help")}</strong>
            <span>{t("shell.help_note")}</span>
          </div>
        </div>
      </aside>

      <nav className="tabbar">
        {items.map((item) => (
          <Link key={item.href} href={item.href} className={pathname === item.href ? "active" : undefined}>
            <Icon name={item.icon} size={20} />
            <span>{t(item.key)}</span>
          </Link>
        ))}
      </nav>

      <div className="topbar">
        <div className="topbar-title">
          <h1>{greet && me?.display_name ? t("common.welcome_name", { name: me.display_name }) : title}</h1>
          <p className="muted">
            {subtitle ||
              (me ? (
                <>
                  <span className="role-badge">{t(`role.${me.role}`)}</span> {me.user_id}
                  {me.district ? ` · ${me.district}` : ""}
                </>
              ) : (
                t("common.loading")
              ))}
          </p>
        </div>
        <div className="topbar-tools">
          <LanguagePicker lang={lang} onChange={setLang} label={t("common.language")} />
          {me ? (
            <span className="avatar-chip" title={`${me.user_id} · ${t(`role.${me.role}`)}`}>
              <span className="avatar">{(me.display_name || me.user_id).slice(0, 1).toUpperCase()}</span>
              <span className="avatar-text">
                <strong>{me.display_name || me.user_id}</strong>
                <em>{t(`role.${me.role}`)}</em>
              </span>
            </span>
          ) : null}
          <button type="button" className="icon-button" onClick={logout} aria-label={t("common.log_out")}>
            <Icon name="logout" />
          </button>
        </div>
      </div>
    </header>
  );
}

// A summary tile: coloured icon, big value, label and note.
export function Stat({
  label,
  value,
  note,
  icon,
  tone = "green",
}: {
  label: string;
  value: string;
  note?: string;
  icon?: string;
  tone?: string;
}) {
  return (
    <div className={`stat tone-${tone}`}>
      {icon ? (
        <span className="stat-icon">
          <Icon name={icon} size={22} />
        </span>
      ) : null}
      <div className="stat-body">
        <strong className="stat-value">{value}</strong>
        <span className="stat-label">{label}</span>
        {note ? <span className="stat-note">{note}</span> : null}
      </div>
    </div>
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
