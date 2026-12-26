-- Idempotent v2 read-only dashboard migration. Run as the demo DB owner.
BEGIN;
CREATE OR REPLACE VIEW demo_employee_tickets WITH (security_barrier=true) AS
    SELECT ticket_id, issue, status, created_at FROM tickets WHERE employee_id = 'E102';
REVOKE ALL ON demo_employee_tickets FROM PUBLIC;
GRANT SELECT ON demo_employee_tickets TO deskpilot_agent;
COMMIT;
