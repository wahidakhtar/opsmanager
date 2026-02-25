-- ============================================================
-- OPS MANAGER - DATABASE SCHEMA
-- ============================================================

-- ============================================================
-- SECTION 1: ENUMS
-- ============================================================

CREATE TYPE user_role AS ENUM (
    'ceo',
    'admin',
    'accountant',
    'manager',
    'coordinator_main',
    'coordinator_reporting'
);

CREATE TYPE status_controlled_by AS ENUM (
    'system',
    'user'
);

CREATE TYPE job_type AS ENUM (
    'installation',
    'audit',
    'cm',
    'dismantle_visit',
    'dismantle_job',
    'broadband'
);

CREATE TYPE update_type AS ENUM (
    'ops',
    'finance'
);

CREATE TYPE payment_status AS ENUM (
    'requested',
    'approved',
    'rejected',
    'executed'
);

CREATE TYPE execution_mode AS ENUM (
    'manual',
    'gateway'
);

CREATE TYPE staged_status AS ENUM (
    'staged',
    'promoted',
    'discarded'
);

CREATE TYPE sub_project_type AS ENUM (
    'bulk',
    'adhoc'
);

CREATE TYPE wcc_status AS ENUM (
    'pending',
    'signed'
);

CREATE TYPE invoice_type AS ENUM (
    'installation',
    'audit',
    'cm',
    'dismantle',
    'broadband'
);

CREATE TYPE invoice_status AS ENUM (
    'draft',
    'raised',
    'submitted',
    'paid',
    'overdue'
);

-- ============================================================
-- SECTION 2: USERS & ACCESS
-- ============================================================

CREATE TABLE users (
    id                    SERIAL PRIMARY KEY,
    name                  TEXT NOT NULL,
    email                 TEXT NOT NULL UNIQUE,
    password_hash         TEXT NOT NULL,
    role                  user_role NOT NULL,
    is_active             BOOLEAN NOT NULL DEFAULT TRUE,
    force_password_change BOOLEAN NOT NULL DEFAULT TRUE,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version               INTEGER NOT NULL DEFAULT 1
);

-- ============================================================
-- SECTION 3: PROJECTS
-- ============================================================

CREATE TABLE projects (
    id         SERIAL PRIMARY KEY,
    name       TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
    created_by INTEGER NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version    INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE sub_projects (
    id               SERIAL PRIMARY KEY,
    project_id       INTEGER NOT NULL REFERENCES projects(id),
    name             TEXT NOT NULL,
    type             sub_project_type NOT NULL DEFAULT 'bulk',
    start_date       DATE,
    client_po_number TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version          INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE user_project_assignments (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    project_id  INTEGER NOT NULL REFERENCES projects(id),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    assigned_by INTEGER NOT NULL REFERENCES users(id),
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (user_id, project_id)
);

-- ============================================================
-- SECTION 4: STATUS DEFINITIONS
-- ============================================================

CREATE TABLE status_definitions (
    id            SERIAL PRIMARY KEY,
    status_value  TEXT NOT NULL UNIQUE,
    entity_types  TEXT[] NOT NULL,
    controlled_by status_controlled_by NOT NULL DEFAULT 'system',
    allowed_from  TEXT[],
    sort_order    INTEGER NOT NULL DEFAULT 0
);

-- ============================================================
-- SECTION 5: FIELD ENGINEERS
-- ============================================================

CREATE TABLE field_engineers (
    id           SERIAL PRIMARY KEY,
    name         TEXT NOT NULL,
    phone        TEXT,
    bank_account TEXT,
    ifsc         TEXT,
    upi_id       TEXT,
    active_flag  BOOLEAN NOT NULL DEFAULT TRUE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version      INTEGER NOT NULL DEFAULT 1
);

-- ============================================================
-- SECTION 6: ACTIVITY RATES
-- For audit/CM cost calculation
-- ============================================================

CREATE TABLE activity_rates (
    id             SERIAL PRIMARY KEY,
    job_type       job_type NOT NULL,
    activity_name  TEXT,
    uom            TEXT NOT NULL,
    rate           NUMERIC(10,2) NOT NULL,
    effective_date DATE NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- SECTION 7: STAGING TABLES
-- Bulk import pools — separate per job type
-- ============================================================

CREATE TABLE staged_audit (
    id               SERIAL PRIMARY KEY,
    sub_project_id   INTEGER NOT NULL REFERENCES sub_projects(id),
    ckt_id           TEXT NOT NULL,
    customer         TEXT,
    address          TEXT,
    state            TEXT,
    lc               TEXT,
    height_m         NUMERIC(6,1),
    import_date      DATE NOT NULL DEFAULT CURRENT_DATE,
    imported_by      INTEGER NOT NULL REFERENCES users(id),
    status           staged_status NOT NULL DEFAULT 'staged',
    promoted_at      TIMESTAMPTZ,
    promoted_by      INTEGER REFERENCES users(id),
    promoted_job_id  INTEGER,
    notes            TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (sub_project_id, ckt_id)
);

CREATE TABLE staged_cm (
    id                    SERIAL PRIMARY KEY,
    sub_project_id        INTEGER NOT NULL REFERENCES sub_projects(id),
    ckt_id                TEXT NOT NULL,
    customer              TEXT,
    address               TEXT,
    state                 TEXT,
    lc                    TEXT,
    height_m              NUMERIC(6,1),
    -- CM-specific: previous audit data
    previous_audit_date   DATE,
    audit_findings        TEXT,
    import_date           DATE NOT NULL DEFAULT CURRENT_DATE,
    imported_by           INTEGER NOT NULL REFERENCES users(id),
    status                staged_status NOT NULL DEFAULT 'staged',
    promoted_at           TIMESTAMPTZ,
    promoted_by           INTEGER REFERENCES users(id),
    promoted_job_id       INTEGER,
    notes                 TEXT,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (sub_project_id, ckt_id)
);

CREATE TABLE staged_dismantle (
    id               SERIAL PRIMARY KEY,
    sub_project_id   INTEGER NOT NULL REFERENCES sub_projects(id),
    ckt_id           TEXT NOT NULL,
    customer         TEXT,
    address          TEXT,
    state            TEXT,
    lc               TEXT,
    height_m         NUMERIC(6,1),
    import_date      DATE NOT NULL DEFAULT CURRENT_DATE,
    imported_by      INTEGER NOT NULL REFERENCES users(id),
    status           staged_status NOT NULL DEFAULT 'staged',
    promoted_at      TIMESTAMPTZ,
    promoted_by      INTEGER REFERENCES users(id),
    promoted_job_id  INTEGER,
    notes            TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (sub_project_id, ckt_id)
);

-- ============================================================
-- SECTION 8: JOB TABLES
-- ============================================================

CREATE TABLE broadband (
    id                 SERIAL PRIMARY KEY,
    project_id         INTEGER NOT NULL REFERENCES projects(id),
    sub_project_id     INTEGER REFERENCES sub_projects(id),
    ckt_id             TEXT NOT NULL,
    customer           TEXT,
    provider           TEXT,
    status             TEXT NOT NULL DEFAULT 'Installing',
    receiving_date     DATE NOT NULL,
    installation_date  DATE,
    termination_date   DATE,
    next_invoice_date  DATE,
    last_recharge_date DATE,
    next_recharge_date DATE,
    client_po_number   TEXT,
    created_by         INTEGER NOT NULL REFERENCES users(id),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version            INTEGER NOT NULL DEFAULT 1,
    UNIQUE (project_id, ckt_id)
);

CREATE TABLE installation_jobs (
    id               SERIAL PRIMARY KEY,
    project_id       INTEGER NOT NULL REFERENCES projects(id),
    sub_project_id   INTEGER REFERENCES sub_projects(id),
    ckt_id           TEXT NOT NULL,
    customer         TEXT,
    status           TEXT NOT NULL DEFAULT 'Permission Awaited',
    receiving_date   DATE NOT NULL,
    permission_date  DATE,
    completion_date  DATE,
    height_m         NUMERIC(6,1),
    address          TEXT,
    city             TEXT,
    lc               TEXT,
    edd              DATE,
    wcc              wcc_status,
    progress         TEXT,
    client_po_number TEXT,
    base_budget      NUMERIC(12,2),
    job_budget       NUMERIC(12,2),
    paid             NUMERIC(12,2) NOT NULL DEFAULT 0,
    balance          NUMERIC(12,2),
    created_by       INTEGER NOT NULL REFERENCES users(id),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version          INTEGER NOT NULL DEFAULT 1,
    UNIQUE (project_id, ckt_id)
);

CREATE TABLE audit_jobs (
    id               SERIAL PRIMARY KEY,
    project_id       INTEGER NOT NULL REFERENCES projects(id),
    sub_project_id   INTEGER REFERENCES sub_projects(id),
    ckt_id           TEXT NOT NULL,
    customer         TEXT,
    status           TEXT NOT NULL DEFAULT 'Permission Awaited',
    receiving_date   DATE NOT NULL,
    permission_date  DATE,
    completion_date  DATE,
    height_m         NUMERIC(6,1),
    address          TEXT,
    state            TEXT,
    lc               TEXT,
    painting_qty     NUMERIC(8,2),
    nut_bolt_qty     NUMERIC(8,2),
    arrester_qty     NUMERIC(8,2),
    earthpit_qty     NUMERIC(8,2),
    earth_cable_qty  NUMERIC(8,2),
    outcome          TEXT,
    audit_report     TEXT,
    client_po_number TEXT,
    base_budget      NUMERIC(12,2),
    job_budget       NUMERIC(12,2),
    paid             NUMERIC(12,2) NOT NULL DEFAULT 0,
    balance          NUMERIC(12,2),
    source_staged_id INTEGER REFERENCES staged_audit(id),
    created_by       INTEGER NOT NULL REFERENCES users(id),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version          INTEGER NOT NULL DEFAULT 1,
    UNIQUE (project_id, ckt_id)
);

CREATE TABLE cm_jobs (
    id               SERIAL PRIMARY KEY,
    project_id       INTEGER NOT NULL REFERENCES projects(id),
    sub_project_id   INTEGER REFERENCES sub_projects(id),
    ckt_id              TEXT NOT NULL,
    customer            TEXT,
    status              TEXT NOT NULL DEFAULT 'Permission Awaited',
    receiving_date      DATE,
    permission_date     DATE,
    completion_date     DATE,
    height_m            NUMERIC(6,1),
    address             TEXT,
    state               TEXT,
    lc                  TEXT,
    painting_qty        NUMERIC(8,2),
    nut_bolt_qty        NUMERIC(8,2),
    arrester_qty        NUMERIC(8,2),
    earthpit_qty        NUMERIC(8,2),
    earth_cable_qty     NUMERIC(8,2),
    wcc                 wcc_status,
    cm_report           TEXT,
    base_budget      NUMERIC(12,2),
    job_budget       NUMERIC(12,2),
    paid             NUMERIC(12,2) NOT NULL DEFAULT 0,
    balance          NUMERIC(12,2),
    source_audit_id  INTEGER REFERENCES audit_jobs(id),
    client_po_number TEXT,
    source_staged_id    INTEGER REFERENCES staged_cm(id),
    created_by          INTEGER NOT NULL REFERENCES users(id),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version             INTEGER NOT NULL DEFAULT 1,
    UNIQUE (project_id, ckt_id)
);

CREATE TABLE dismantle_visits (
    id               SERIAL PRIMARY KEY,
    project_id       INTEGER NOT NULL REFERENCES projects(id),
    sub_project_id   INTEGER REFERENCES sub_projects(id),
    ckt_id           TEXT NOT NULL,
    customer         TEXT,
    status           TEXT NOT NULL DEFAULT 'Permission Awaited',
    receiving_date   DATE,
    permission_date  DATE,
    completion_date  DATE,
    height_m         NUMERIC(6,1),
    address          TEXT,
    state            TEXT,
    lc               TEXT,
    outcome          TEXT,
    tx_copy          TEXT,
    base_budget      NUMERIC(12,2),
    job_budget       NUMERIC(12,2),
    paid             NUMERIC(12,2) NOT NULL DEFAULT 0,
    balance          NUMERIC(12,2),
    source_staged_id INTEGER REFERENCES staged_dismantle(id),
    client_po_number TEXT,
    created_by       INTEGER NOT NULL REFERENCES users(id),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version          INTEGER NOT NULL DEFAULT 1,
    UNIQUE (project_id, ckt_id)
);

CREATE TABLE dismantle_jobs (
    id               SERIAL PRIMARY KEY,
    project_id       INTEGER NOT NULL REFERENCES projects(id),
    sub_project_id   INTEGER REFERENCES sub_projects(id),
    ckt_id           TEXT NOT NULL,
    customer         TEXT,
    status           TEXT NOT NULL DEFAULT 'Permission Awaited',
    receiving_date   DATE,
    permission_date  DATE,
    completion_date  DATE,
    height_m         NUMERIC(6,1),
    address          TEXT,
    state            TEXT,
    lc               TEXT,
    wcc              wcc_status,
    base_budget      NUMERIC(12,2),
    scrap_value      NUMERIC(12,2),
    job_budget       NUMERIC(12,2),
    paid             NUMERIC(12,2) NOT NULL DEFAULT 0,
    balance          NUMERIC(12,2),
    source_visit_id  INTEGER REFERENCES dismantle_visits(id),
    client_po_number TEXT,
    created_by       INTEGER NOT NULL REFERENCES users(id),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version          INTEGER NOT NULL DEFAULT 1,
    UNIQUE (project_id, ckt_id)
);

-- ============================================================
-- SECTION 9: BROADBAND CHILD TABLES
-- ============================================================

CREATE TABLE purchase_orders (
    id         SERIAL PRIMARY KEY,
    broadband_id INTEGER NOT NULL REFERENCES broadband(id),
    po_number  TEXT,
    po_start   DATE,
    po_end     DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version    INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE recharges (
    id            SERIAL PRIMARY KEY,
    broadband_id  INTEGER NOT NULL REFERENCES broadband(id),
    recharge_date DATE NOT NULL,
    validity      NUMERIC(6,1) NOT NULL,
    uom           TEXT NOT NULL CHECK (uom IN ('months', 'days')),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE downtime_tickets (
    id             SERIAL PRIMARY KEY,
    broadband_id   INTEGER NOT NULL REFERENCES broadband(id),
    start_datetime TIMESTAMPTZ NOT NULL,
    close_datetime TIMESTAMPTZ,
    downtime_text  TEXT,
    rfo            TEXT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version        INTEGER NOT NULL DEFAULT 1
);

-- ============================================================
-- SECTION 10: INVOICES
-- Money coming in — client pays us
-- ============================================================

CREATE TABLE invoices (
    id                    SERIAL PRIMARY KEY,
    invoice_number        TEXT NOT NULL,
    invoice_type          invoice_type NOT NULL,
    -- For installation: links to single job
    job_type              job_type,
    job_id                INTEGER,
    -- For audit/CM bulk: links to sub_project
    sub_project_id        INTEGER REFERENCES sub_projects(id),
    -- For broadband: links to circuit + PO
    broadband_id          INTEGER REFERENCES broadband(id),
    purchase_order_id     INTEGER REFERENCES purchase_orders(id),
    -- For dismantle monthly: billing period
    billing_month         INTEGER CHECK (billing_month BETWEEN 1 AND 12),
    billing_year          INTEGER,
    invoice_date          DATE,
    due_date              DATE,
    status                invoice_status NOT NULL DEFAULT 'draft',
    payment_received_date DATE,
    remarks               TEXT,
    created_by            INTEGER NOT NULL REFERENCES users(id),
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version               INTEGER NOT NULL DEFAULT 1
);

-- ============================================================
-- SECTION 11: PAYMENTS (money out — we pay FEs)
-- Single table: requested → approved → rejected → executed
-- ============================================================

CREATE TABLE payments (
    id                    SERIAL PRIMARY KEY,
    job_type              job_type NOT NULL,
    job_id                INTEGER NOT NULL,
    requested_by          INTEGER NOT NULL REFERENCES users(id),
    amount                NUMERIC(12,2) NOT NULL,
    remarks               TEXT,
    status                payment_status NOT NULL DEFAULT 'requested',
    approved_by           INTEGER REFERENCES users(id),
    approved_at           TIMESTAMPTZ,
    rejected_by           INTEGER REFERENCES users(id),
    rejected_at           TIMESTAMPTZ,
    rejection_reason      TEXT,
    execution_mode        execution_mode,
    transaction_reference TEXT,
    executed_by           INTEGER REFERENCES users(id),
    executed_at           TIMESTAMPTZ,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version               INTEGER NOT NULL DEFAULT 1
);

-- ============================================================
-- SECTION 12: SURCHARGES (money out — additional charges to FEs)
-- Same lifecycle as payments
-- ============================================================

CREATE TABLE surcharges (
    id                    SERIAL PRIMARY KEY,
    job_type              job_type NOT NULL,
    job_id                INTEGER NOT NULL,
    reason                TEXT NOT NULL,
    fe_id                 INTEGER REFERENCES field_engineers(id),
    amount                NUMERIC(12,2) NOT NULL,
    client_approval       BOOLEAN NOT NULL DEFAULT FALSE,
    remarks               TEXT,
    status                payment_status NOT NULL DEFAULT 'requested',
    approved_by           INTEGER REFERENCES users(id),
    approved_at           TIMESTAMPTZ,
    rejected_by           INTEGER REFERENCES users(id),
    rejected_at           TIMESTAMPTZ,
    rejection_reason      TEXT,
    execution_mode        execution_mode,
    transaction_reference TEXT,
    executed_by           INTEGER REFERENCES users(id),
    executed_at           TIMESTAMPTZ,
    requested_by          INTEGER NOT NULL REFERENCES users(id),
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version               INTEGER NOT NULL DEFAULT 1
);


-- ============================================================
-- SECTION 11b: JOB FE ASSIGNMENTS
-- Which FEs worked on which job — handles multiple FEs and reassignments
-- ============================================================

CREATE TABLE job_fe_assignments (
    id               SERIAL PRIMARY KEY,
    job_type         job_type NOT NULL,
    job_id           INTEGER NOT NULL,
    fe_id            INTEGER NOT NULL REFERENCES field_engineers(id),
    work_description TEXT,
    final_cost       NUMERIC(12,2),
    assigned_at      DATE NOT NULL DEFAULT CURRENT_DATE,
    assigned_by      INTEGER NOT NULL REFERENCES users(id),
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- SECTION 11c: REFUNDS
-- Money returned by FE (advance recovery etc.)
-- ============================================================

CREATE TABLE refunds (
    id               SERIAL PRIMARY KEY,
    job_type         job_type NOT NULL,
    job_id           INTEGER NOT NULL,
    fe_id            INTEGER REFERENCES field_engineers(id),
    amount           NUMERIC(12,2) NOT NULL,
    reason           TEXT,
    status           payment_status NOT NULL DEFAULT 'requested',
    approved_by      INTEGER REFERENCES users(id),
    approved_at      TIMESTAMPTZ,
    rejected_by      INTEGER REFERENCES users(id),
    rejected_at      TIMESTAMPTZ,
    rejection_reason TEXT,
    executed_by      INTEGER REFERENCES users(id),
    executed_at      TIMESTAMPTZ,
    requested_by     INTEGER NOT NULL REFERENCES users(id),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    version          INTEGER NOT NULL DEFAULT 1
);

-- ============================================================
-- SECTION 13: JOB UPDATES
-- Timestamped log per job — ops and finance streams separate
-- ============================================================

CREATE TABLE job_updates (
    id          SERIAL PRIMARY KEY,
    job_type    job_type NOT NULL,
    job_id      INTEGER NOT NULL,
    update_type update_type NOT NULL,
    update_date DATE NOT NULL DEFAULT CURRENT_DATE,
    update_text TEXT NOT NULL,
    created_by  INTEGER NOT NULL REFERENCES users(id),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- SECTION 14: ACTIVITY LOG
-- Immutable audit trail
-- ============================================================

CREATE TABLE activity_logs (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER REFERENCES users(id),
    entity_name TEXT NOT NULL,
    entity_id   INTEGER,
    action      TEXT NOT NULL,
    old_value   JSONB,
    new_value   JSONB,
    ip_address  TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- SECTION 15: NOTIFICATIONS
-- ============================================================

CREATE TABLE notifications (
    id           SERIAL PRIMARY KEY,
    user_id      INTEGER NOT NULL REFERENCES users(id),
    type         TEXT NOT NULL,
    reference_id INTEGER,
    message      TEXT,
    is_read      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- SECTION 16: INDEXES
-- ============================================================

CREATE INDEX idx_broadband_project           ON broadband(project_id);
CREATE INDEX idx_broadband_sub_project       ON broadband(sub_project_id);
CREATE INDEX idx_installation_project        ON installation_jobs(project_id);
CREATE INDEX idx_installation_sub_project    ON installation_jobs(sub_project_id);
CREATE INDEX idx_audit_project               ON audit_jobs(project_id);
CREATE INDEX idx_audit_sub_project           ON audit_jobs(sub_project_id);
CREATE INDEX idx_cm_project                  ON cm_jobs(project_id);
CREATE INDEX idx_cm_sub_project              ON cm_jobs(sub_project_id);
CREATE INDEX idx_dismantle_visit_project     ON dismantle_visits(project_id);
CREATE INDEX idx_dismantle_visit_sub_project ON dismantle_visits(sub_project_id);
CREATE INDEX idx_dismantle_job_project       ON dismantle_jobs(project_id);
CREATE INDEX idx_dismantle_job_sub_project   ON dismantle_jobs(sub_project_id);
CREATE INDEX idx_staged_audit_sub_project    ON staged_audit(sub_project_id);
CREATE INDEX idx_staged_audit_status         ON staged_audit(status);
CREATE INDEX idx_staged_cm_sub_project       ON staged_cm(sub_project_id);
CREATE INDEX idx_staged_cm_status            ON staged_cm(status);
CREATE INDEX idx_staged_dismantle_sub_project ON staged_dismantle(sub_project_id);
CREATE INDEX idx_staged_dismantle_status     ON staged_dismantle(status);
CREATE INDEX idx_payments_job                ON payments(job_type, job_id);
CREATE INDEX idx_payments_status             ON payments(status);
CREATE INDEX idx_surcharges_job              ON surcharges(job_type, job_id);
CREATE INDEX idx_surcharges_status           ON surcharges(status);
CREATE INDEX idx_invoices_type               ON invoices(invoice_type);
CREATE INDEX idx_invoices_sub_project        ON invoices(sub_project_id);
CREATE INDEX idx_invoices_status             ON invoices(status);
CREATE INDEX idx_job_updates_job             ON job_updates(job_type, job_id);
CREATE INDEX idx_activity_logs_entity        ON activity_logs(entity_name, entity_id);
CREATE INDEX idx_activity_logs_user          ON activity_logs(user_id);
CREATE INDEX idx_notifications_user          ON notifications(user_id, is_read);
CREATE INDEX idx_job_fe_assignments_job      ON job_fe_assignments(job_type, job_id);
CREATE INDEX idx_job_fe_assignments_fe       ON job_fe_assignments(fe_id);
CREATE INDEX idx_refunds_job                 ON refunds(job_type, job_id);
CREATE INDEX idx_activity_rates_job_date     ON activity_rates(job_type, effective_date);

-- ============================================================
-- SECTION 17: SEED DATA — STATUS DEFINITIONS
-- ============================================================

INSERT INTO status_definitions (status_value, entity_types, controlled_by, allowed_from, sort_order) VALUES
-- Broadband statuses
('Installing',         ARRAY['broadband'],                                                        'system', NULL,                                                           1),
('Live',               ARRAY['broadband'],                                                        'system', ARRAY['Installing'],                                            2),
('Down',               ARRAY['broadband'],                                                        'system', ARRAY['Live'],                                                  3),
('Terminated',         ARRAY['broadband'],                                                        'system', ARRAY['Live', 'Down'],                                          4),
-- Mast shared statuses
('Permission Awaited', ARRAY['installation','audit','cm','dismantle_visit','dismantle_job'],      'system', NULL,                                                           1),
('Open',               ARRAY['installation','audit','cm','dismantle_visit','dismantle_job'],      'system', ARRAY['Permission Awaited'],                                    2),
('Hold',               ARRAY['installation','audit','cm','dismantle_visit','dismantle_job'],      'user',   ARRAY['Permission Awaited','Open'],                             3),
('Completed',          ARRAY['installation','audit','cm','dismantle_visit','dismantle_job'],      'system', ARRAY['Open'],                                                  4),
('Cancelled',          ARRAY['installation','audit','cm','dismantle_visit','dismantle_job'],      'user',   ARRAY['Permission Awaited','Open','Hold'],                      5),
-- Installation only
('Rectification',      ARRAY['installation','cm'],                                                'user',   ARRAY['Completed'],                                             6),
-- Audit/CM only
('Permission Issue',   ARRAY['audit','cm'],                                                       'user',   ARRAY['Permission Awaited','Open'],                             6),
('Approval Awaited',   ARRAY['audit','cm'],                                                       'user',   ARRAY['Permission Awaited','Open'],                             7);
