"use client";

import { useEffect, useState } from "react";

import { useDistrict } from "../../district";
import { useI18n } from "../../i18n";
import { FarmerCard, Header, Records, RecordsView, useSession } from "../../shell";

// The district's farmers (names and phones masked), and one farmer's records,
// read-only. Opened directly with ?farmer=F0036 from a query's View button.
export default function OfficerFarmersPage() {
  const { lang, setLang, applyProfile, t } = useI18n();
  const me = useSession(applyProfile);
  const { farmers, error } = useDistrict();
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<{ farmer: Record<string, unknown>; records: Records } | null>(null);
  const [failed, setFailed] = useState(false);

  async function open(farmerId: string) {
    const response = await fetch(`/api/officer/farmers/${farmerId}`);
    if (!response.ok) {
      setFailed(true);
      return;
    }
    setSelected(await response.json());
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  useEffect(() => {
    const farmer = new URLSearchParams(window.location.search).get("farmer");
    if (farmer) open(farmer);
    // Once, on arrival.
  }, []);

  const needle = query.trim().toLowerCase();
  const shown = farmers.filter(
    (farmer) =>
      !needle ||
      farmer.farmer_id.toLowerCase().includes(needle) ||
      String(farmer.village).toLowerCase().includes(needle) ||
      (farmer.crops || []).some((crop) => crop.includes(needle)),
  );

  return (
    <main className="wide">
      <div className="card">
        <Header title={t("officer.farmers")} subtitle={t("officer.farmers_note")} me={me} lang={lang} setLang={setLang} t={t} />
        {error || failed ? <p className="error">{t("common.request_failed")}</p> : null}

        {selected ? (
          <section className="panel">
            <button type="button" className="secondary small" onClick={() => setSelected(null)}>
              ← {t("officer.back")}
            </button>
            <FarmerCard farmer={selected.farmer} t={t} />
            <RecordsView records={selected.records} t={t} />
          </section>
        ) : (
          <section className="panel">
            <input
              className="search-input"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={t("officer.search")}
            />
            {shown.length === 0 ? <p className="muted">{t("officer.empty")}</p> : null}
            <div className="cards">
              {shown.map((farmer) => (
                <button key={farmer.farmer_id} type="button" className="record-card clickable" onClick={() => open(farmer.farmer_id)}>
                  <strong>
                    {farmer.farmer_id} · {farmer.name}
                  </strong>
                  <span className="muted">
                    {farmer.village} · {String(farmer.land_acres)} · {(farmer.crops || []).join(", ")}
                  </span>
                </button>
              ))}
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
