-- 003_tickets.sql
-- Escalation tickets (M7, P33). SELECT policies live in 002_rls.sql.
--
-- A farmer may open a ticket only for themselves; identity comes from the JWT
-- through app.user_id, never from the request body. Ticket messages are
-- visible exactly when their ticket is visible to the caller.

DROP POLICY IF EXISTS tickets_farmer_insert ON app.tickets;
CREATE POLICY tickets_farmer_insert ON app.tickets FOR INSERT WITH CHECK (
    current_setting('app.role', true) = 'farmer'
    AND farmer_id = current_setting('app.user_id', true)
    AND status = 'open'
);

ALTER TABLE app.ticket_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.ticket_messages FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS ticket_messages_visible ON app.ticket_messages;
CREATE POLICY ticket_messages_visible ON app.ticket_messages FOR SELECT USING (
    ticket_id IN (SELECT ticket_id FROM app.tickets)
);
