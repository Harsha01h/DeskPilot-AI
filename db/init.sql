-- All records are synthetic. No personal contact data is needed by the agent.
CREATE TABLE employees (
    employee_id text PRIMARY KEY CHECK (employee_id ~ '^E[0-9]{3}$'),
    department text NOT NULL CHECK (department IN ('Engineering','HR','IT','Finance')),
    annual_leave integer NOT NULL CHECK (annual_leave >= 0),
    used_leave integer NOT NULL CHECK (used_leave BETWEEN 0 AND annual_leave)
);
INSERT INTO employees VALUES ('E101','HR',20,3),('E102','Engineering',20,8),('E103','IT',20,11);
CREATE TABLE tickets (
    ticket_id uuid PRIMARY KEY,
    employee_id text NOT NULL REFERENCES employees(employee_id),
    issue text NOT NULL CHECK (char_length(issue) BETWEEN 1 AND 500),
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open','closed')),
    created_at timestamptz NOT NULL DEFAULT now()
);

-- psql reads the independent application password from the container environment.
\getenv agent_password AGENT_DB_PASSWORD
CREATE ROLE deskpilot_agent LOGIN PASSWORD :'agent_password';
REVOKE ALL ON TABLE employees, tickets FROM PUBLIC;
GRANT CONNECT ON DATABASE deskpilot TO deskpilot_agent;
GRANT USAGE ON SCHEMA public TO deskpilot_agent;
GRANT SELECT (employee_id, department, annual_leave, used_leave) ON employees TO deskpilot_agent;
GRANT INSERT (ticket_id, employee_id, issue) ON tickets TO deskpilot_agent;
-- Column SELECT is required for the ON CONFLICT target, not for reading ticket content.
GRANT SELECT (ticket_id) ON tickets TO deskpilot_agent;

-- Idempotent v2 read-only dashboard migration. Run as the demo DB owner.
BEGIN;
CREATE OR REPLACE VIEW demo_employee_tickets WITH (security_barrier=true) AS
    SELECT ticket_id, issue, status, created_at FROM tickets WHERE employee_id = 'E102';
REVOKE ALL ON demo_employee_tickets FROM PUBLIC;
GRANT SELECT ON demo_employee_tickets TO deskpilot_agent;
COMMIT;
