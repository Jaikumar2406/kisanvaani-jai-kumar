-- Admin dashboard (P43). The admin runs the system but never reads farmers'
-- private rows: farmer.* policies have no admin branch, and the admin views
-- only aggregate tickets. Safety events hold no question text.

ALTER TABLE app.safety_events ADD COLUMN IF NOT EXISTS language TEXT;
ALTER TABLE app.safety_events ADD COLUMN IF NOT EXISTS outcome TEXT;

ALTER TABLE app.safety_events ENABLE ROW LEVEL SECURITY;

-- Any signed-in role may record an event from its own answer (via the gateway).
DROP POLICY IF EXISTS safety_events_insert ON app.safety_events;
CREATE POLICY safety_events_insert ON app.safety_events FOR INSERT WITH CHECK (
    current_setting('app.role', true) IN ('farmer', 'field_officer', 'expert', 'admin')
);

-- Only the admin reads them.
DROP POLICY IF EXISTS safety_events_admin ON app.safety_events;
CREATE POLICY safety_events_admin ON app.safety_events FOR SELECT USING (
    current_setting('app.role', true) = 'admin'
);

-- Audit log: sign-ins, and every time an expert or officer opens a farmer's
-- records, replies or resolves. An entry can only be written as yourself, and
-- only the admin reads them.
ALTER TABLE app.audit_log ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS audit_insert_self ON app.audit_log;
CREATE POLICY audit_insert_self ON app.audit_log FOR INSERT WITH CHECK (
    current_setting('app.role', true) IN ('farmer', 'field_officer', 'expert', 'admin')
    AND actor_id = current_setting('app.user_id', true)
    AND role = current_setting('app.role', true)
);

DROP POLICY IF EXISTS audit_admin_read ON app.audit_log;
CREATE POLICY audit_admin_read ON app.audit_log FOR SELECT USING (
    current_setting('app.role', true) = 'admin'
);

-- An expert's own activity for the expert dashboard: replies and resolves by
-- this expert only (resolved tickets are hidden from experts by RLS, so the
-- counts come from the audit log). Nothing about other people is returned.
CREATE OR REPLACE FUNCTION app.my_expert_activity()
RETURNS TABLE (ts TIMESTAMPTZ, action TEXT, resource TEXT)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = app, pg_temp AS $$
    SELECT a.ts, a.action, a.resource
    FROM app.audit_log a
    WHERE current_setting('app.role', true) = 'expert'
      AND a.actor_id = current_setting('app.user_id', true)
      AND a.action IN ('expert.reply', 'expert.resolve')
      AND a.ts > now() - interval '30 days'
    ORDER BY a.ts DESC
$$;
REVOKE ALL ON FUNCTION app.my_expert_activity() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.my_expert_activity() TO kv_app;

-- Per-district counts for the admin map: how many farmers and expert tickets
-- each district has. Numbers only, never a farmer row, and only for the admin.
CREATE OR REPLACE FUNCTION app.admin_district_counts()
RETURNS TABLE (district TEXT, farmers BIGINT, tickets BIGINT, open_tickets BIGINT)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = app, farmer, pg_temp AS $$
    SELECT f.district,
           count(DISTINCT f.farmer_id),
           count(t.ticket_id),
           count(t.ticket_id) FILTER (WHERE t.status = 'open')
    FROM farmer.farmers f
    LEFT JOIN app.tickets t ON t.farmer_id = f.farmer_id
    WHERE current_setting('app.role', true) = 'admin'
    GROUP BY f.district
    ORDER BY f.district
$$;
REVOKE ALL ON FUNCTION app.admin_district_counts() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.admin_district_counts() TO kv_app;
