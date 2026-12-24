#!/bin/sh
#  G102 (FU-2977; the Owner's ruling of 23 Dec 2026, decision sheet A2): the loopback reference database of MADE-UP
#  records for the change-capture job of .github/workflows/heavy_tools_live.yml ONLY (run once by the postgres image's
#  own entrypoint, at the database's first start, inside the container). Every person, address and company below is
#  the fixture maker's (integration_tests/fixtures/migration/make.py person(1..4): names from the fixture name lists,
#  addresses at example domains, companies "(made up)"); nothing real. The reader the connector signs in as is made
#  here with the password the job made (HEAVY_REF_PASSWORD, random, masked, never printed); it may read the two tables
#  and replicate, nothing else. The publication is made here so the connector makes none (read only).
set -eu
psql -v ON_ERROR_STOP=1 --quiet --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -v ref_pw="$HEAVY_REF_PASSWORD" <<'SQL'
CREATE TABLE customers (id integer PRIMARY KEY, first_name text NOT NULL, last_name text NOT NULL, email text,
                        company_name text, town text, updated_at timestamptz NOT NULL);
CREATE TABLE orders (id integer PRIMARY KEY, customer_id integer NOT NULL, item text NOT NULL, quantity integer NOT NULL,
                     updated_at timestamptz NOT NULL);
INSERT INTO customers VALUES
  (7001, 'Bexima', 'Dummerfield', 'bexima.dummerfield@example.org', 'Mockridge Cycles Ltd (made up)', 'Sampleford',
   '2026-11-03T10:00:00Z'),
  (7003, 'Delphix', 'Placeholt', 'delphix.placeholt@example.com', 'Placeholt Prints Ltd (made up)', 'Fixton',
   '2026-11-03T11:00:00Z');
INSERT INTO orders VALUES (9001, 7001, 'made-up crate', 3, '2026-11-03T12:00:00Z');
CREATE ROLE reference_reader WITH LOGIN REPLICATION PASSWORD :'ref_pw';
GRANT SELECT ON customers, orders TO reference_reader;
CREATE PUBLICATION dbz_publication FOR TABLE customers, orders;
SQL
