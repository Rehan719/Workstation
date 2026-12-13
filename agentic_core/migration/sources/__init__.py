"""Migration sources (Phase 16): each keeps the source contract (agentic_core/migration/contract.py, contract/1).

  files.py   the file source over a mandate's uploaded set (W3105, merged round G16 BM-04; P16.6)
  sql.py     the SQLite source over a SQLite file a person uploaded: read only, untrusted, bounded (W3115 in part,
             merged round G24 BM-14; P16.17)

PostgreSQL and MySQL/MariaDB (BM-14's drivers), REST and SFTP (BM-15) sources come in their own rounds; nothing here
reaches the network."""
