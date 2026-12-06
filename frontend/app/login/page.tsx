"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { LanguagePicker, useI18n } from "../i18n";

// Demo accounts across the pack's languages (labels are data, not UI text).
const DEMO_ACCOUNTS = [
  { id: "F0001", label: "F0001 · Indore · हिन्दी" },
  { id: "F0012", label: "F0012 · Nashik · मराठी" },
  { id: "F0023", label: "F0023 · Warangal · తెలుగు" },
  { id: "F0033", label: "F0033 · Thanjavur · தமிழ்" },
  { id: "F0036", label: "F0036 · Erode · English" },
  { id: "S001", label: "S001 · Field officer · Indore" },
  { id: "S008", label: "S008 · Field officer · Erode" },
  { id: "S101", label: "S101 · Expert · crop health, inputs" },
  { id: "S103", label: "S103 · Expert · finance, schemes" },
];

export default function LoginPage() {
  const router = useRouter();
  const { lang, setLang, t } = useI18n();
  const [id, setId] = useState("F0001");
  const [code, setCode] = useState("123456");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id, code }),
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
      router.push(role === "expert" ? "/expert" : role === "field_officer" ? "/officer" : "/ask");
    } catch {
      setError(t("common.cannot_reach"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <div className="card">
        <div className="row" style={{ justifyContent: "space-between" }}>
          <h1>{t("login.title")}</h1>
          <LanguagePicker lang={lang} onChange={setLang} label={t("common.language")} />
        </div>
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
          <button type="submit" disabled={busy}>
            {busy ? t("login.signing_in") : t("login.sign_in")}
          </button>
        </form>
        {error ? <p className="error">{error}</p> : null}
        <p className="muted" style={{ marginTop: 18 }}>
          {t("login.pick_account")}
        </p>
        <div className="samples">
          {DEMO_ACCOUNTS.map((account) => (
            <button key={account.id} type="button" onClick={() => setId(account.id)}>
              {account.label}
            </button>
          ))}
        </div>
      </div>
    </main>
  );
}
