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

-- Experts (M9, P41): reply to and resolve tickets they can see, i.e. open or
-- answered tickets in their own domains. app.domains comes from app.staff on
-- the server, never from the request.
DROP POLICY IF EXISTS tickets_expert_update ON app.tickets;
CREATE POLICY tickets_expert_update ON app.tickets FOR UPDATE
USING (
    current_setting('app.role', true) = 'expert'
    AND status IN ('open', 'answered')
    AND domain = ANY (string_to_array(current_setting('app.domains', true), ','))
)
WITH CHECK (
    current_setting('app.role', true) = 'expert'
    AND status IN ('answered', 'resolved')
    AND domain = ANY (string_to_array(current_setting('app.domains', true), ','))
);

DROP POLICY IF EXISTS ticket_messages_expert_insert ON app.ticket_messages;
CREATE POLICY ticket_messages_expert_insert ON app.ticket_messages FOR INSERT WITH CHECK (
    current_setting('app.role', true) = 'expert'
    AND author_role = 'expert'
    AND author_id = current_setting('app.user_id', true)
    AND ticket_id IN (SELECT ticket_id FROM app.tickets)
);

-- Resolving hides the ticket from the expert (the SELECT policy shows only
-- open/answered tickets), and PostgreSQL checks an updated row against the
-- SELECT policies too. So resolve goes through this function, which makes the
-- same checks itself: caller is an expert, ticket in their domains and still
-- open or answered.
CREATE OR REPLACE FUNCTION app.resolve_ticket(p_ticket_id BIGINT) RETURNS BOOLEAN
LANGUAGE sql SECURITY DEFINER SET search_path = app, pg_temp AS $$
    WITH done AS (
        UPDATE app.tickets
        SET status = 'resolved', updated_at = now(), resolved_at = now()
        WHERE ticket_id = p_ticket_id
          AND status IN ('open', 'answered')
          AND current_setting('app.role', true) = 'expert'
          AND domain = ANY (string_to_array(current_setting('app.domains', true), ','))
        RETURNING 1
    )
    SELECT count(*) > 0 FROM done;
$$;
REVOKE ALL ON FUNCTION app.resolve_ticket(BIGINT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.resolve_ticket(BIGINT) TO kv_app;
