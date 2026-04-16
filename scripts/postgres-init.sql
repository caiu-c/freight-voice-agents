-- Bootstrapped on container first-start. Creates DBs used by the stack.
CREATE DATABASE langfuse;

\c freight_voice;

-- LangGraph checkpointer uses its own schema via SQL migration on startup.
-- Application tables below.

CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE IF NOT EXISTS app.customer (
    id           SERIAL PRIMARY KEY,
    document     VARCHAR(20) UNIQUE NOT NULL,   -- CNPJ/CPF (masked at boundary)
    name         VARCHAR(200) NOT NULL,
    phone        VARCHAR(30),
    tier         VARCHAR(20) DEFAULT 'standard', -- standard|premium|enterprise
    region       VARCHAR(10),                    -- sudeste|sul|norte|…
    created_at   TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS app.shipment (
    id             SERIAL PRIMARY KEY,
    tracking_code  VARCHAR(30) UNIQUE NOT NULL,
    customer_id    INT REFERENCES app.customer(id),
    origin_city    VARCHAR(80),
    dest_city      VARCHAR(80),
    weight_kg      NUMERIC(10,2),
    modal          VARCHAR(20),  -- rodoviario|aereo|maritimo
    status         VARCHAR(30),  -- created|picked|in_transit|delivered|delayed
    eta            DATE,
    created_at     TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS app.shipment_event (
    id            SERIAL PRIMARY KEY,
    shipment_id   INT REFERENCES app.shipment(id),
    event_type    VARCHAR(40),
    city          VARCHAR(80),
    occurred_at   TIMESTAMPTZ,
    notes         TEXT
);

CREATE INDEX IF NOT EXISTS idx_shipment_customer ON app.shipment(customer_id);
CREATE INDEX IF NOT EXISTS idx_event_shipment ON app.shipment_event(shipment_id, occurred_at DESC);
