-- 002_rls.sql
-- Grants for the non-superuser app role (created by the seed loader) and
-- Row-Level Security on private farmer.* tables.
--
-- Session identity is set per transaction by data-service:
--   app.role, app.user_id, app.district, app.domains
-- The loader connects as the superuser/owner, which bypasses RLS.

GRANT USAGE ON SCHEMA ref, market, ops, farmer, app TO kv_app;
GRANT SELECT ON ALL TABLES IN SCHEMA ref, market, ops TO kv_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA farmer, app TO kv_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA farmer, app TO kv_app;

-- farmers: farmer sees own; officer sees own district; expert sees ticket farmer.
ALTER TABLE farmer.farmers ENABLE ROW LEVEL SECURITY;
ALTER TABLE farmer.farmers FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS farmers_own ON farmer.farmers;
CREATE POLICY farmers_own ON farmer.farmers FOR SELECT USING (
    current_setting('app.role', true) = 'farmer'
    AND farmer_id = current_setting('app.user_id', true)
);
DROP POLICY IF EXISTS farmers_officer ON farmer.farmers;
CREATE POLICY farmers_officer ON farmer.farmers FOR SELECT USING (
    current_setting('app.role', true) = 'field_officer'
    AND district = current_setting('app.district', true)
);
DROP POLICY IF EXISTS farmers_expert ON farmer.farmers;
CREATE POLICY farmers_expert ON farmer.farmers FOR SELECT USING (
    current_setting('app.role', true) = 'expert'
    AND farmer_id IN (
        SELECT farmer_id FROM app.tickets
        WHERE status IN ('open', 'answered')
          AND domain = ANY (string_to_array(current_setting('app.domains', true), ','))
    )
);

-- Child private tables share three policies: own, officer-district, expert-ticket.
DO $$
DECLARE
    t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'orders', 'storage_bookings', 'loans', 'ledger',
        'insurance_claims', 'subsidy_applications'
    ] LOOP
        EXECUTE format('ALTER TABLE farmer.%I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('ALTER TABLE farmer.%I FORCE ROW LEVEL SECURITY', t);

        EXECUTE format('DROP POLICY IF EXISTS %I ON farmer.%I', t || '_own', t);
        EXECUTE format(
            $f$CREATE POLICY %I ON farmer.%I FOR SELECT USING (
                current_setting('app.role', true) = 'farmer'
                AND farmer_id = current_setting('app.user_id', true)
            )$f$, t || '_own', t);

        EXECUTE format('DROP POLICY IF EXISTS %I ON farmer.%I', t || '_officer', t);
        EXECUTE format(
            $f$CREATE POLICY %I ON farmer.%I FOR SELECT USING (
                current_setting('app.role', true) = 'field_officer'
                AND farmer_id IN (
                    SELECT farmer_id FROM farmer.farmers
                    WHERE district = current_setting('app.district', true)
                )
            )$f$, t || '_officer', t);

        EXECUTE format('DROP POLICY IF EXISTS %I ON farmer.%I', t || '_expert', t);
        EXECUTE format(
            $f$CREATE POLICY %I ON farmer.%I FOR SELECT USING (
                current_setting('app.role', true) = 'expert'
                AND farmer_id IN (
                    SELECT farmer_id FROM app.tickets
                    WHERE status IN ('open', 'answered')
                      AND domain = ANY (string_to_array(current_setting('app.domains', true), ','))
                )
            )$f$, t || '_expert', t);
    END LOOP;
END $$;

-- SECURITY DEFINER breaks the farmers -> tickets -> farmers policy recursion.
CREATE OR REPLACE FUNCTION app.farmer_in_district(p_farmer_id TEXT, p_district TEXT)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, farmer
AS $$
    SELECT EXISTS (
        SELECT 1 FROM farmer.farmers
        WHERE farmer_id = p_farmer_id AND district = p_district
    );
$$;
GRANT EXECUTE ON FUNCTION app.farmer_in_district(TEXT, TEXT) TO kv_app;

-- Tickets: a farmer sees own; an officer sees farmers in their district; an
-- expert sees only their domains; admin may see all tickets (not farmer rows).
ALTER TABLE app.tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.tickets FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS tickets_farmer ON app.tickets;
CREATE POLICY tickets_farmer ON app.tickets FOR SELECT USING (
    current_setting('app.role', true) = 'farmer'
    AND farmer_id = current_setting('app.user_id', true)
);

DROP POLICY IF EXISTS tickets_officer ON app.tickets;
CREATE POLICY tickets_officer ON app.tickets FOR SELECT USING (
    current_setting('app.role', true) = 'field_officer'
    AND app.farmer_in_district(farmer_id, current_setting('app.district', true))
);

DROP POLICY IF EXISTS tickets_expert ON app.tickets;
CREATE POLICY tickets_expert ON app.tickets FOR SELECT USING (
    current_setting('app.role', true) = 'expert'
    AND status IN ('open', 'answered')
    AND domain = ANY (string_to_array(current_setting('app.domains', true), ','))
);

DROP POLICY IF EXISTS tickets_admin ON app.tickets;
CREATE POLICY tickets_admin ON app.tickets FOR SELECT USING (
    current_setting('app.role', true) = 'admin'
);
