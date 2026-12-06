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
