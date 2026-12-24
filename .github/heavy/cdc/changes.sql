--  G102 (FU-2977): the made-up changes made once the connector runs (after its snapshot read the rows init.sh made),
--  so the change log holds a read, a create, an update and a delete, as the recording does. Made-up records only.
INSERT INTO customers VALUES (7002, 'Corvane', 'Synthwick', 'corvane.synthwick@example.net',
                              'Fixtureby Foods Ltd (made up)', 'Mockbury', '2026-11-04T10:00:00Z');
UPDATE customers SET town = 'Placeham', updated_at = '2026-11-05T10:00:00Z' WHERE id = 7001;
DELETE FROM customers WHERE id = 7003;
INSERT INTO orders VALUES (9002, 7002, 'made-up parcel', 1, '2026-11-06T10:00:00Z');
