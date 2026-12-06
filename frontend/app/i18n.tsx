"use client";

// UI languages (P38). Every label comes from locales/<lang>.json; a test fails
// if a key is missing in any language. The choice is remembered per browser;
// until the farmer picks one, their profile language is used.

import { useCallback, useEffect, useState } from "react";

import en from "../locales/en.json";
import hi from "../locales/hi.json";
import mr from "../locales/mr.json";
import ta from "../locales/ta.json";
import te from "../locales/te.json";

export const LANGUAGES = ["en", "hi", "mr", "te", "ta"] as const;
export type Lang = (typeof LANGUAGES)[number];

// Each language named in its own script, so a farmer can find theirs.
export const LANGUAGE_NAMES: Record<Lang, string> = {
  en: "English",
  hi: "हिन्दी",
  mr: "मराठी",
  te: "తెలుగు",
  ta: "தமிழ்",
};

type Messages = Record<string, string | string[]>;
const MESSAGES: Record<Lang, Messages> = { en, hi, mr, te, ta };
const STORAGE_KEY = "kv_lang";

function isLang(value: unknown): value is Lang {
  return typeof value === "string" && (LANGUAGES as readonly string[]).includes(value);
}

function storedLang(): Lang | null {
  try {
    const value = window.localStorage.getItem(STORAGE_KEY);
    return isLang(value) ? value : null;
  } catch {
    return null;
  }
}

export function useI18n() {
  const [lang, setLangState] = useState<Lang>("en");
  const [chosen, setChosen] = useState(false);

  useEffect(() => {
    const saved = storedLang();
    if (saved) {
      setLangState(saved);
      setChosen(true);
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = useCallback((next: Lang) => {
    setLangState(next);
    setChosen(true);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Private mode: the choice lasts for this page only.
    }
  }, []);

  // The profile language applies only until the farmer picks one.
  const applyProfile = useCallback(
    (profile: string | null | undefined) => {
      if (!chosen && !storedLang() && isLang(profile)) setLangState(profile);
    },
    [chosen],
  );

  const t = useCallback(
    (key: string, values: Record<string, string | number> = {}) => {
      const raw = MESSAGES[lang][key] ?? MESSAGES.en[key] ?? key;
      const text = Array.isArray(raw) ? raw.join(" ") : raw;
      return text.replace(/\{(\w+)\}/g, (_, name: string) => String(values[name] ?? ""));
    },
    [lang],
  );

  const list = useCallback(
    (key: string): string[] => {
      const raw = MESSAGES[lang][key] ?? MESSAGES.en[key];
      return Array.isArray(raw) ? raw : [];
    },
    [lang],
  );

  return { lang, setLang, applyProfile, t, list };
}

export function LanguagePicker({
  lang,
  onChange,
  label,
}: {
  lang: Lang;
  onChange: (lang: Lang) => void;
  label: string;
}) {
  return (
    <label className="language-picker">
      <span>{label}</span>
      <select value={lang} onChange={(event) => onChange(event.target.value as Lang)}>
        {LANGUAGES.map((code) => (
          <option key={code} value={code}>
            {LANGUAGE_NAMES[code]}
          </option>
        ))}
      </select>
    </label>
  );
}
