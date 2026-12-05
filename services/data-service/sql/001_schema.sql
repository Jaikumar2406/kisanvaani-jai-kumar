-- 001_schema.sql
-- Target schemas and tables for KisanVaani. Column names follow the data pack.
-- Idempotent: CREATE ... IF NOT EXISTS. Re-run safe; the seed loader truncates.

CREATE SCHEMA IF NOT EXISTS ref;
CREATE SCHEMA IF NOT EXISTS market;
CREATE SCHEMA IF NOT EXISTS ops;
CREATE SCHEMA IF NOT EXISTS farmer;
CREATE SCHEMA IF NOT EXISTS app;

-- ---------------------------------------------------------------------------
-- ref: public reference data and safety rules
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ref.chemicals (
    chemical       TEXT PRIMARY KEY,
    type           TEXT,
    status         TEXT,
    aliases        TEXT,
    notes          TEXT,
    dataset_note   TEXT
);

CREATE TABLE IF NOT EXISTS ref.chemical_aliases (
    alias_norm     TEXT PRIMARY KEY,
    chemical       TEXT NOT NULL,
    source         TEXT
);

CREATE TABLE IF NOT EXISTS ref.dose_limits (
    chemical                              TEXT NOT NULL,
    crop                                  TEXT NOT NULL,
    target                                TEXT NOT NULL,
    max_dose_per_acre                     NUMERIC,
    dose_unit                             TEXT,
    water_litres_per_acre                 NUMERIC,
    pre_harvest_interval_days             INTEGER,
    max_sprays_per_season                 INTEGER,
    do_not_spray_if_rain_within_hours     INTEGER,
    dataset_note                          TEXT,
    PRIMARY KEY (chemical, crop, target)
);

CREATE TABLE IF NOT EXISTS ref.msp_procurement (
    commodity                               TEXT NOT NULL,
    season                                  TEXT NOT NULL,
    msp_rs_per_quintal                      NUMERIC,
    coop_procurement_rate_rs_per_quintal    NUMERIC,
    coop_procures                           TEXT,
    note                                    TEXT,
    PRIMARY KEY (commodity, season)
);

CREATE TABLE IF NOT EXISTS ref.glossary (
    term        TEXT NOT NULL,
    language    TEXT NOT NULL,
    romanised   TEXT,
    english     TEXT,
    category    TEXT,
    PRIMARY KEY (term, language)
);

CREATE TABLE IF NOT EXISTS ref.schemes (
    scheme_id             TEXT PRIMARY KEY,
    name                  TEXT,
    domain                TEXT,
    current_document      TEXT,
    superseded_documents  TEXT,
    states                TEXT
);

CREATE TABLE IF NOT EXISTS ref.depots (
    depot_id         TEXT PRIMARY KEY,
    name             TEXT,
    state            TEXT,
    district         TEXT,
    villages_served  TEXT,
    phone            TEXT,
    open_hours       TEXT
);

-- ---------------------------------------------------------------------------
-- market and ops: public operational data
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS market.mandi_prices (
    id               BIGSERIAL PRIMARY KEY,
    date             DATE NOT NULL,
    state            TEXT,
    district         TEXT,
    mandi            TEXT,
    commodity        TEXT,
    variety          TEXT,
    unit             TEXT,
    min_price        NUMERIC,
    max_price        NUMERIC,
    modal_price      NUMERIC,
    arrivals_tonnes  NUMERIC,
    source           TEXT
);
CREATE INDEX IF NOT EXISTS mandi_prices_lookup
    ON market.mandi_prices (district, commodity, date);

CREATE TABLE IF NOT EXISTS ops.depot_inventory (
    depot_id           TEXT NOT NULL,
    item_id            TEXT NOT NULL,
    item_name          TEXT,
    unit               TEXT,
    qty_available      NUMERIC,
    price_rs_per_unit  NUMERIC,
    next_restock_date  DATE,
    last_updated       TIMESTAMPTZ,
    PRIMARY KEY (depot_id, item_id)
);

CREATE TABLE IF NOT EXISTS ops.cold_storage (
    facility_id                       TEXT PRIMARY KEY,
    name                              TEXT,
    state                             TEXT,
    district                          TEXT,
    location                          TEXT,
    capacity_quintal                  NUMERIC,
    free_quintal                      NUMERIC,
    rate_rs_per_quintal_per_month     NUMERIC,
    suitable_for                      TEXT,
    min_booking_quintal               NUMERIC,
    last_updated                      TIMESTAMPTZ
);

-- ---------------------------------------------------------------------------
-- farmer: private records (Row-Level Security added in 002_rls.sql)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS farmer.farmers (
    farmer_id           TEXT PRIMARY KEY,
    name                TEXT,
    phone               TEXT,
    state               TEXT,
    district            TEXT,
    village             TEXT,
    preferred_language  TEXT,
    land_acres          NUMERIC,
    category            TEXT,
    crops               TEXT,
    field_officer_id    TEXT,
    member_since        DATE
);

CREATE TABLE IF NOT EXISTS farmer.orders (
    order_id           TEXT PRIMARY KEY,
    farmer_id          TEXT NOT NULL,
    depot_id           TEXT,
    item_id            TEXT,
    item_name          TEXT,
    qty                NUMERIC,
    unit               TEXT,
    amount_rs          NUMERIC,
    payment_mode       TEXT,
    status             TEXT,
    ordered_on         DATE,
    expected_delivery  DATE,
    delivered_on       DATE,
    delay_reason       TEXT
);
CREATE INDEX IF NOT EXISTS orders_farmer ON farmer.orders (farmer_id);

CREATE TABLE IF NOT EXISTS farmer.storage_bookings (
    booking_id        TEXT PRIMARY KEY,
    farmer_id         TEXT NOT NULL,
    facility_id       TEXT,
    commodity         TEXT,
    quantity_quintal  NUMERIC,
    from_date         DATE,
    to_date           DATE,
    status            TEXT,
    amount_due_rs     NUMERIC
);
CREATE INDEX IF NOT EXISTS bookings_farmer ON farmer.storage_bookings (farmer_id);

CREATE TABLE IF NOT EXISTS farmer.loans (
    loan_id                      TEXT PRIMARY KEY,
    farmer_id                    TEXT NOT NULL,
    type                         TEXT,
    sanctioned_limit_rs          NUMERIC,
    outstanding_rs               NUMERIC,
    interest_rate_pct            NUMERIC,
    prompt_repayment_rate_pct    NUMERIC,
    next_due_date                DATE,
    next_due_amount_rs           NUMERIC,
    status                       TEXT,
    days_overdue                 INTEGER,
    lender                       TEXT
);
CREATE INDEX IF NOT EXISTS loans_farmer ON farmer.loans (farmer_id);

CREATE TABLE IF NOT EXISTS farmer.ledger (
    txn_id                        TEXT PRIMARY KEY,
    farmer_id                     TEXT NOT NULL,
    date                          DATE,
    type                          TEXT,
    amount_rs                     NUMERIC,
    description                   TEXT,
    reference                     TEXT,
    member_account_balance_rs     NUMERIC
);
CREATE INDEX IF NOT EXISTS ledger_farmer ON farmer.ledger (farmer_id);

CREATE TABLE IF NOT EXISTS farmer.insurance_claims (
    claim_id             TEXT PRIMARY KEY,
    farmer_id            TEXT NOT NULL,
    scheme               TEXT,
    crop                 TEXT,
    season               TEXT,
    sum_insured_rs       NUMERIC,
    loss_reported_on     DATE,
    cause                TEXT,
    status               TEXT,
    assessed_loss_pct    NUMERIC,
    approved_amount_rs   NUMERIC,
    paid_on              DATE,
    rejection_reason     TEXT
);
CREATE INDEX IF NOT EXISTS claims_farmer ON farmer.insurance_claims (farmer_id);

CREATE TABLE IF NOT EXISTS farmer.subsidy_applications (
    application_id  TEXT PRIMARY KEY,
    farmer_id       TEXT NOT NULL,
    scheme_id       TEXT,
    applied_on      DATE,
    area_acres      NUMERIC,
    status          TEXT,
    subsidy_rs      NUMERIC,
    paid_on         DATE,
    note            TEXT
);
CREATE INDEX IF NOT EXISTS subsidies_farmer ON farmer.subsidy_applications (farmer_id);

-- ---------------------------------------------------------------------------
-- app: accounts, logs, tickets, documents, data quality
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS app.staff (
    staff_id   TEXT PRIMARY KEY,
    name       TEXT,
    role       TEXT,
    state      TEXT,
    district   TEXT,
    villages   TEXT,
    domains    TEXT,
    languages  TEXT
);

CREATE TABLE IF NOT EXISTS app.accounts (
    account_id     TEXT PRIMARY KEY,
    role           TEXT,
    active         BOOLEAN DEFAULT TRUE,
    last_login_at  TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS app.queries (
    query_id      BIGSERIAL PRIMARY KEY,
    user_id       TEXT,
    role          TEXT,
    district      TEXT,
    language      TEXT,
    input_mode    TEXT,
    text_masked   TEXT,
    intents       TEXT,
    agents_used   TEXT,
    outcome       TEXT,
    verdict       TEXT,
    confidence    NUMERIC,
    answer_text   TEXT,
    sources_json  JSONB,
    trace_json    JSONB,
    usage_json    JSONB,
    created_at    TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX IF NOT EXISTS queries_user ON app.queries (user_id, created_at);

CREATE TABLE IF NOT EXISTS app.tickets (
    ticket_id           BIGSERIAL PRIMARY KEY,
    query_id            BIGINT,
    farmer_id           TEXT,
    domain              TEXT,
    reason_rule         TEXT,
    language            TEXT,
    status              TEXT DEFAULT 'open',
    assigned_expert_id  TEXT,
    context_snapshot    JSONB,
    created_at          TIMESTAMPTZ DEFAULT now(),
    updated_at          TIMESTAMPTZ,
    resolved_at         TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS tickets_status_domain ON app.tickets (status, domain);

CREATE TABLE IF NOT EXISTS app.ticket_messages (
    message_id    BIGSERIAL PRIMARY KEY,
    ticket_id     BIGINT,
    author_role   TEXT,
    author_id     TEXT,
    text          TEXT,
    language      TEXT,
    created_at    TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.safety_events (
    event_id       BIGSERIAL PRIMARY KEY,
    query_id       BIGINT,
    stage          TEXT,
    rule_id        TEXT,
    verdict        TEXT,
    detail_masked  TEXT,
    created_at     TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.audit_log (
    event_id   BIGSERIAL PRIMARY KEY,
    actor_id   TEXT,
    role       TEXT,
    action     TEXT,
    resource   TEXT,
    ts         TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.documents (
    doc_id          TEXT PRIMARY KEY,
    path            TEXT,
    title           TEXT,
    format          TEXT,
    language        TEXT,
    domain          TEXT,
    state           TEXT,
    crop            TEXT,
    version         TEXT,
    effective_from  DATE,
    supersedes      TEXT,
    superseded_by   TEXT,
    publisher       TEXT,
    is_current      BOOLEAN,
    ocr_confidence  NUMERIC,
    chunk_count     INTEGER,
    indexed_at      TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS app.data_quality_issues (
    issue_id     BIGSERIAL PRIMARY KEY,
    source       TEXT,
    table_name   TEXT,
    row_ref      TEXT,
    issue_type   TEXT,
    detail       TEXT,
    action       TEXT,
    created_at   TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app.quarantined_rows (
    id       BIGSERIAL PRIMARY KEY,
    source   TEXT,
    row_ref  TEXT,
    raw      JSONB,
    reason   TEXT
);
