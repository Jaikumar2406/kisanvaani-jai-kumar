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
