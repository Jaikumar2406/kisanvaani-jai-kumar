"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { LanguagePicker, useI18n } from "../i18n";

// "Who are you?" first: each role card signs in with that role's demo account
// and opens its own page. Other demo accounts and the ID/code form stay below.
// Account labels are data, not UI text.
const ROLES = [
  {
    role: "farmer",
    icon: "🌾",
    accounts: [
      { id: "F0001", label: "F0001 · Indore · हिन्दी" },
      { id: "F0012", label: "F0012 · Nashik · मराठी" },
      { id: "F0023", label: "F0023 · Warangal · తెలుగు" },
      { id: "F0033", label: "F0033 · Thanjavur · தமிழ்" },
      { id: "F0036", label: "F0036 · Erode · English" },
    ],
  },
  {
    role: "expert",
    icon: "🔬",
    accounts: [
      { id: "S101", label: "S101 · crop health, inputs" },
      { id: "S103", label: "S103 · finance, schemes" },
    ],
  },
  {
    role: "field_officer",
    icon: "🧭",
    accounts: [
      { id: "S001", label: "S001 · Indore" },
      { id: "S008", label: "S008 · Erode" },
    ],
  },
  { role: "admin", icon: "🛠️", accounts: [{ id: "S900", label: "S900 · Admin" }] },
];

const HOME: Record<string, string> = {
  farmer: "/dashboard",
  expert: "/expert",
  field_officer: "/officer",
  admin: "/admin",
};

export default function LoginPage() {
  const router = useRouter();
  const { lang, setLang, t } = useI18n();
  const [id, setId] = useState("F0001");
  const [code, setCode] = useState("123456");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  async function signIn(loginId: string) {
    setBusy(loginId);
    setError(null);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: loginId, code }),
      });
      if (!response.ok) {
        setError(
          response.status === 404
            ? t("login.unknown_id")
            : response.status === 401
              ? t("login.wrong_code")
              : t("login.failed"),
        );
        return;
      }
      // Each role lands on its own screen.
      const { role } = (await response.json()) as { role: string };
      router.push(HOME[role] || "/ask");
    } catch {
      setError(t("common.cannot_reach"));
    } finally {
      setBusy(null);
    }
  }

  function submit(event: React.FormEvent) {
    event.preventDefault();
    signIn(id);
  }

  return (
    <main>
      <div className="card wide">
        <div className="appbar">
          <Link className="brand" href="/">
            <svg width="24" height="24" viewBox="0 0 32 32" aria-hidden="true">
              <path d="M16 2l12 7v14l-12 7-12-7V9z" fill="currentColor" />
              <path d="M16 8c-4 4-5 9-1 16 1-5 4-9 8-11-3 0-5 1-7 3 0-3 0-5 0-8z" fill="#c6f35c" />
            </svg>
            KisanVaani
          </Link>
          <div className="appbar-tools">
            <LanguagePicker lang={lang} onChange={setLang} label={t("common.language")} />
          </div>
        </div>
        <div className="page-title">
          <h1>{t("login.who")}</h1>
          <p className="muted">{t("login.who_note")}</p>
        </div>

        <div className="role-grid">
          {ROLES.map((item) => (
            <div className="role-card" key={item.role}>
              <button
                type="button"
                className="role-main"
                onClick={() => signIn(item.accounts[0].id)}
                disabled={busy !== null}
              >
                <span className="role-icon" aria-hidden="true">
                  {item.icon}
                </span>
                <strong>{t(`role.${item.role}`)}</strong>
                <span className="role-desc">{t(`role.${item.role}.desc`)}</span>
                <span className="role-go">
                  {busy === item.accounts[0].id ? t("login.signing_in") : t("role.open", { id: item.accounts[0].id })}
                </span>
              </button>
              {item.accounts.length > 1 ? (
                <div className="samples">
                  {item.accounts.slice(1).map((account) => (
                    <button
                      key={account.id}
                      type="button"
                      onClick={() => signIn(account.id)}
                      disabled={busy !== null}
                    >
                      {account.label}
                    </button>
                  ))}
                </div>
              ) : null}
            </div>
          ))}
        </div>

        {error ? <p className="error">{error}</p> : null}

        <details className="manual-login">
          <summary>{t("login.with_id")}</summary>
          <p className="muted">{t("login.demo_note")}</p>
          <form onSubmit={submit}>
            <label htmlFor="id">{t("login.id")}</label>
            <input
              id="id"
              value={id}
              onChange={(event) => setId(event.target.value)}
              autoComplete="username"
              required
            />
            <label htmlFor="code">{t("login.code")}</label>
            <input
              id="code"
              value={code}
              onChange={(event) => setCode(event.target.value)}
              autoComplete="one-time-code"
              required
            />
            <button type="submit" disabled={busy !== null}>
              {busy === id ? t("login.signing_in") : t("login.sign_in")}
            </button>
          </form>
        </details>
      </div>
    </main>
  );
}
