"use client";

import { useRouter } from "next/navigation";

import { useJson } from "../farmer";
import { Icon } from "../icons";
import { LANGUAGE_NAMES, LANGUAGES, useI18n } from "../i18n";
import { Header, useSession } from "../shell";

type Profile = Record<string, unknown> & { crops?: string[] };

// Settings: the screen language, the account (names and phones masked), and
// signing out. Every role has it.
export default function SettingsPage() {
  const router = useRouter();
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const profile = useJson<Profile>("/api/me/profile");

  async function logout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.replace("/login");
  }

  const rows: [string, string][] = me
    ? [
        [t("settings.id"), me.user_id],
        [t("settings.role"), t(`role.${me.role}`)],
        ...(me.district ? ([[t("settings.district"), me.district]] as [string, string][]) : []),
        ...(profile && me.role === "farmer"
          ? ([
              [t("field.village"), String(profile.village ?? "")],
              [t("field.crops"), (profile.crops || []).join(", ")],
              [t("field.land_acres"), String(profile.land_acres ?? "")],
              [t("field.phone"), String(profile.phone ?? "")],
            ] as [string, string][])
          : []),
      ]
    : [];

  return (
    <main className="wide">
      <div className="card">
        <Header title={t("settings.title")} subtitle={t("settings.note")} me={me} lang={lang} setLang={setLang} t={t} />
        <div className="dash-grid">
          <section className="panel">
            <h2>{t("settings.language")}</h2>
            <p className="muted">{t("settings.language_note")}</p>
            <div className="lang-grid">
              {LANGUAGES.map((code) => (
                <button
                  key={code}
                  type="button"
                  className={code === lang ? "lang-choice active" : "lang-choice"}
                  onClick={() => setLang(code)}
                >
                  {LANGUAGE_NAMES[code]}
                  {code === lang ? <Icon name="check" /> : null}
                </button>
              ))}
            </div>
          </section>
          <section className="panel">
            <h2>{t("settings.account")}</h2>
            <dl className="settings-list">
              {rows.map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{value || "–"}</dd>
                </div>
              ))}
            </dl>
            <p className="muted">{t("settings.privacy")}</p>
            <button type="button" className="danger" onClick={logout}>
              <Icon name="logout" /> {t("common.log_out")}
            </button>
          </section>
        </div>
      </div>
    </main>
  );
}
