#!/bin/bash
echo "Dropping and recreating database..."
docker compose exec -T db psql -U opsuser -d postgres << SQL
SELECT pg_terminate_backend(pid)
FROM pg_stat_activity
WHERE datname = 'opsmanager' AND pid <> pg_backend_pid();

DROP DATABASE IF EXISTS opsmanager;
CREATE DATABASE opsmanager;
SQL

echo "Loading schema..."
docker compose exec -T db psql -U opsuser -d opsmanager < scripts/schema.sql

echo "Loading seed data..."
docker compose exec -T db psql -U opsuser -d opsmanager << SQL
INSERT INTO users (name, email, password_hash, role, force_password_change)
VALUES ('Wahid Akhtar', 'wahid@company.com', '\$2b\$12\$MwVqkRuIsVbNZUiNbncXMetMO8VVT6heoawJWhz7Ww9in/NpReaJe', 'admin', false);

INSERT INTO projects (name, status, created_by) VALUES ('Telecom Infra 2026', 'active', 1);
INSERT INTO projects (name, status, created_by) VALUES ('Mast Installation 2026', 'active', 1);
SQL

echo "Done. Database is clean and ready."
