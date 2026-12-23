"""Migration sources (Phase 16): each keeps the source contract (agentic_core/migration/contract.py, contract/1).

  files.py   the file source over a mandate's uploaded set (W3105, merged round G16 BM-04; P16.6)
  sql.py     the SQLite source over a SQLite file a person uploaded: read only, untrusted, bounded (W3115 in part,
             merged round G24 BM-14; P16.17)

  remote.py  the pulled sources (G96; P16.17's server part, P16.18): a paged REST API, an SFTP folder and a PostgreSQL
             or MySQL/MariaDB database, read only, each opened only by the one pull gate (agentic_core/adapters/pull.py,
             its switch off until the Owner's word, P16.27)

Nothing here opens a connection or reads the process environment: a pull asks the gate."""
