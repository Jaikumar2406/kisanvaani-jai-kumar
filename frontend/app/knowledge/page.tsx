"use client";

import { useState } from "react";

import { Icon } from "../icons";
import { useI18n } from "../i18n";
import { Header, useSession } from "../shell";

type Hit = {
  title?: string;
  file_name?: string;
  section?: string | null;
  page?: number | null;
  effective_from?: string | null;
  score?: number;
  text?: string;
};

// Knowledge base search for experts: the same current documents the assistant
// cites, with their source, so a reply can quote the guide.
export default function KnowledgePage() {
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<Hit[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function search(event: React.FormEvent) {
    event.preventDefault();
    if (query.trim().length < 2) return;
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/kb/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
      });
      if (!response.ok) throw new Error(String(response.status));
      const data = await response.json();
      setHits((data.results as Hit[]) || []);
    } catch {
      setError(t("common.request_failed"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="wide">
      <div className="card">
        <Header title={t("expert.kb_title")} subtitle={t("expert.kb_note")} me={me} lang={lang} setLang={setLang} t={t} />
        <section className="panel">
          <form onSubmit={search} className="kb-form">
            <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t("expert.kb_placeholder")} />
            <button type="submit" disabled={busy}>
              <Icon name="arrow" /> {busy ? t("ask.asking") : t("expert.kb_search")}
            </button>
          </form>
          {error ? <p className="error">{error}</p> : null}
          {hits && hits.length === 0 ? <p className="muted">{t("expert.kb_none")}</p> : null}
          <ul className="kb-results">
            {(hits || []).map((hit, index) => (
              <li key={index}>
                <div className="kb-head">
                  <strong>{hit.title}</strong>
                  {typeof hit.score === "number" ? <span className="chip">{Math.round(hit.score * 100)}%</span> : null}
                </div>
                <div className="muted">
                  {hit.file_name}
                  {hit.section ? ` · ${hit.section}` : ""}
                  {hit.page ? ` · p.${hit.page}` : ""}
                  {hit.effective_from ? ` · ${t("ask.as_of", { date: hit.effective_from })}` : ""}
                </div>
                <p className="kb-text">{(hit.text || "").slice(0, 600)}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </main>
  );
}
