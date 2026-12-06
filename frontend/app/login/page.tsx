"use client";

// Sign in: "Who are you?" first, then a short flow for that role.
//   Sign in:        ID -> send code -> enter code -> (first time) choose your name -> your page
//   Create account: farmers only. Name, phone, district, language -> code -> your new ID -> your page
// Staff accounts (field officer, expert, admin) come from the cooperative and
// cannot be self-created. This demo has no SMS provider: the code is DEMO_OTP in
// .env and is never shown on screen. The phone number is used for the code only
// and not stored.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Logo } from "../icons";
import { LANGUAGE_NAMES, LANGUAGES, Lang, LanguagePicker, useI18n } from "../i18n";

type Role = "farmer" | "expert" | "field_officer" | "admin";

const ROLES: { role: Role; icon: string; accounts: { id: string; label: string }[] }[] = [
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

type Step = "id" | "code" | "name" | "created";

export default function LoginPage() {
  const router = useRouter();
  const { lang, setLang, t } = useI18n();
  const [role, setRole] = useState<Role | null>(null);
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [step, setStep] = useState<Step>("id");
  const [id, setId] = useState("");
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [district, setDistrict] = useState("");
  const [language, setLanguage] = useState<Lang>("hi");
  const [districts, setDistricts] = useState<string[]>([]);
  const [newId, setNewId] = useState("");
  const [home, setHome] = useState("/dashboard");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetch("/api/auth/districts")
      .then((response) => (response.ok ? response.json() : { districts: [] }))
      .then((data) => {
        setDistricts(data.districts as string[]);
        setDistrict((data.districts as string[])[0] || "");
      })
      .catch(() => setDistricts([]));
  }, []);

  function choose(next: Role) {
    const spec = ROLES.find((item) => item.role === next);
    setRole(next);
    setMode("signin");
    setStep("id");
    setId(spec?.accounts[0].id || "");
    setCode("");
    setError(null);
  }

  async function call(url: string, body: unknown): Promise<Response | null> {
    setBusy(true);
    setError(null);
    try {
      return await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    } catch {
      setError(t("common.cannot_reach"));
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function sendCode(event: React.FormEvent) {
    event.preventDefault();
    const response = await call("/api/auth/code", mode === "signin" ? { id: id.trim() } : { phone });
    if (!response) return;
    if (!response.ok) {
      setError(response.status === 404 ? t("login.unknown_id") : response.status === 400 ? t("auth.bad_phone") : t("login.failed"));
      return;
    }
    setCode("");
    setStep("code");
  }

  async function verify(event: React.FormEvent) {
    event.preventDefault();
    if (mode === "signup") {
      const response = await call("/api/auth/signup", { name, phone, district, language, code });
      if (!response) return;
      if (!response.ok) {
        setError(response.status === 401 ? t("login.wrong_code") : t("login.failed"));
        return;
      }
      setNewId(((await response.json()) as { id: string }).id);
      setLang(language);
      setHome("/dashboard");
      setStep("created");
      return;
    }
    const response = await call("/api/auth/login", { id: id.trim(), code });
    if (!response) return;
    if (!response.ok) {
      setError(response.status === 404 ? t("login.unknown_id") : response.status === 401 ? t("login.wrong_code") : t("login.failed"));
      return;
    }
    const signedIn = (await response.json()) as { role: string };
    const target = HOME[signedIn.role] || "/ask";
    // First time here: ask what to call them.
    const named = await fetch("/api/me/name")
      .then((reply) => (reply.ok ? reply.json() : {}))
      .catch(() => ({}));
    if ((named as { display_name?: string }).display_name) {
      router.push(target);
    } else {
      setHome(target);
      setStep("name");
    }
  }

  async function saveName(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    try {
      await fetch("/api/me/name", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name }),
      });
    } finally {
      setBusy(false);
    }
    router.push(home);
  }

  const spec = ROLES.find((item) => item.role === role);
  // Progress dots: 1 who you are, 2 the code, 3 your name or your new ID.
  const position = step === "id" ? 0 : step === "code" ? 1 : 2;

  return (
    <main className="login-page">
      <div className="card wide">
        <div className="appbar">
          <Link className="brand" href="/">
            <Logo size={24} />
            KisanVaani
          </Link>
          <div className="appbar-tools">
            <LanguagePicker lang={lang} onChange={setLang} label={t("common.language")} />
          </div>
        </div>
        <div className="page-title">
          <h1>{t("login.who")}</h1>
          <p className="muted">{t("auth.who_note")}</p>
        </div>

        <div className="role-grid">
          {ROLES.map((item) => (
            <button
              key={item.role}
              type="button"
              className={role === item.role ? "role-main selected" : "role-main"}
              onClick={() => choose(item.role)}
            >
              <span className="role-icon" aria-hidden="true">
                {item.icon}
              </span>
              <strong>{t(`role.${item.role}`)}</strong>
              <span className="role-desc">{t(`role.${item.role}.desc`)}</span>
              <span className="role-go">{t("auth.continue_as", { role: t(`role.${item.role}`) })} →</span>
            </button>
          ))}
        </div>

        {role && spec ? (
          <section className="auth-panel">
            <div className="auth-head">
              <span className="role-icon" aria-hidden="true">
                {spec.icon}
              </span>
              <div>
                <strong>{t(`role.${role}`)}</strong>
                <span className="muted">{t(`auth.step.${step}`)}</span>
              </div>
              <ol className="auth-steps" aria-hidden="true">
                {[0, 1, 2].map((index) => (
                  <li key={index} className={index <= position ? "done" : ""}>
                    {index + 1}
                  </li>
                ))}
              </ol>
            </div>

            {step === "id" ? (
              <>
                {role === "farmer" ? (
                  <div className="tabs">
                    <button type="button" className={mode === "signin" ? "tab active" : "tab"} onClick={() => setMode("signin")}>
                      {t("auth.signin")}
                    </button>
                    <button type="button" className={mode === "signup" ? "tab active" : "tab"} onClick={() => setMode("signup")}>
                      {t("auth.signup")}
                    </button>
                  </div>
                ) : (
                  <p className="muted">{t("auth.staff_note")}</p>
                )}

                {mode === "signin" ? (
                  <form onSubmit={sendCode}>
                    <label htmlFor="id">{t("login.id")}</label>
                    <input id="id" value={id} onChange={(event) => setId(event.target.value)} autoComplete="username" required />
                    <div className="samples">
                      {spec.accounts.map((account) => (
                        <button key={account.id} type="button" onClick={() => setId(account.id)}>
                          {account.label}
                        </button>
                      ))}
                    </div>
                    <button type="submit" disabled={busy || !id.trim()}>
                      {busy ? t("login.signing_in") : t("auth.send_code")}
                    </button>
                  </form>
                ) : (
                  <form onSubmit={sendCode}>
                    <label htmlFor="name">{t("auth.your_name")}</label>
                    <input id="name" value={name} onChange={(event) => setName(event.target.value)} maxLength={40} required />
                    <label htmlFor="phone">{t("auth.phone")}</label>
                    <input
                      id="phone"
                      value={phone}
                      onChange={(event) => setPhone(event.target.value)}
                      inputMode="tel"
                      placeholder="+91 98765 43210"
                      required
                    />
                    <div className="form-row">
                      <div>
                        <label htmlFor="district">{t("settings.district")}</label>
                        <select id="district" value={district} onChange={(event) => setDistrict(event.target.value)}>
                          {districts.map((name) => (
                            <option key={name} value={name}>
                              {name}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label htmlFor="language">{t("common.language")}</label>
                        <select id="language" value={language} onChange={(event) => setLanguage(event.target.value as Lang)}>
                          {LANGUAGES.map((code) => (
                            <option key={code} value={code}>
                              {LANGUAGE_NAMES[code]}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>
                    <p className="muted small-note">{t("auth.phone_note")}</p>
                    <button type="submit" disabled={busy || !name.trim() || !phone.trim()}>
                      {busy ? t("login.signing_in") : t("auth.send_code")}
                    </button>
                  </form>
                )}
              </>
            ) : null}

            {step === "code" ? (
              <form onSubmit={verify}>
                <p className="muted">{t("auth.code_sent", { to: mode === "signin" ? id : phone })}</p>
                <label htmlFor="code">{t("login.code")}</label>
                <input
                  id="code"
                  className="code-input"
                  value={code}
                  onChange={(event) => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))}
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  placeholder="••••••"
                  autoFocus
                  required
                />
                <div className="row">
                  <button type="button" className="secondary" onClick={() => setStep("id")}>
                    ← {t("auth.back")}
                  </button>
                  <button type="submit" disabled={busy || code.length < 4}>
                    {busy ? t("login.signing_in") : mode === "signup" ? t("auth.verify_create") : t("auth.verify")}
                  </button>
                </div>
              </form>
            ) : null}

            {step === "name" ? (
              <form onSubmit={saveName}>
                <label htmlFor="display">{t("auth.call_you")}</label>
                <input
                  id="display"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  maxLength={40}
                  autoFocus
                  required
                />
                <p className="muted small-note">{t("auth.name_note")}</p>
                <div className="row">
                  <button type="button" className="secondary" onClick={() => router.push(home)}>
                    {t("auth.skip")}
                  </button>
                  <button type="submit" disabled={busy || !name.trim()}>
                    {t("auth.save_continue")}
                  </button>
                </div>
              </form>
            ) : null}

            {step === "created" ? (
              <div className="created">
                <p>{t("auth.created", { name })}</p>
                <p className="new-id">{newId}</p>
                <p className="muted">{t("auth.keep_id")}</p>
                <button type="button" onClick={() => router.push(home)}>
                  {t("auth.go_dashboard")} →
                </button>
              </div>
            ) : null}

            {error ? <p className="error">{error}</p> : null}
          </section>
        ) : null}
      </div>
    </main>
  );
}
