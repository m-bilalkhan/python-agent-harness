# SQLite vs PostgreSQL: Embedding, License, and Max Database Size

## Summary
SQLite is an embedded, public‑domain C library that stores data in a single file and has no separate server process, while PostgreSQL is a client‑server open‑source RDBMS released under the permissive PostgreSQL License. SQLite’s maximum database file size ranges from about 17.5 TB (default 4 KB page) to ~281 TB (max 64 KB page), whereas PostgreSQL advertises an "unlimited" database size, limited only by the underlying operating system and storage hardware.

## Findings

### 1. Runtime architecture
- **SQLite** runs **embedded** inside the application process. It is a C‑language library that is linked directly into the program; there is no standalone server process, no inter‑process communication (IPC), and no network port. Opening a database is merely a file‑open operation [3][1].
- **PostgreSQL** uses a **client‑server** model. A server process listens on a TCP port (or Unix socket), authenticates connections, and manages multiple concurrent client connections. Each client connection spawns a server process, and all data exchange occurs over the network protocol [6][5].

### 2. License
- **SQLite** is released into the **public domain**. The entire source code, documentation, and build products have been dedicated to the public domain by the authors; no license is required to use or modify it [2].
- **PostgreSQL** uses the **PostgreSQL License**, a permissive, OSI‑certified BSD‑style license. It allows free use, modification, and redistribution (including in commercial products) provided the original copyright notice is retained [4][1].

### 3. Maximum database size
- **SQLite**’s maximum database file size depends on the page size selected at compile time:
  - With the default 4 KB page size and the default page‑count limit (4294967294 pages), the database can grow to about **17.5 TB** [1].
  - With the maximum page size of 65 KB, the file can reach about **281 TB** [1]. (Earlier documentation cited a theoretical 2 TiB limit due to OS file‑size constraints, but the internal SQLite limit is far higher when large pages are used.)
- **PostgreSQL** advertises an **unlimited** database size. The official limits table states “database size – unlimited” and notes that the only practical constraint is the operating system’s file‑size limit and available disk storage [5].

## Disagreements and gaps
- Some older sources claim SQLite has a hard 2 TiB ceiling because of POSIX/Windows file‑size limits, but the current SQLite documentation explicitly provides the 17.5 TB (default) and 281 TB (max page‑size) figures, indicating the limit is configurable and often higher in practice.
- PostgreSQL’s “unlimited” claim is technically bounded by the OS and filesystem; the documentation itself acknowledges this practical ceiling, but no fixed numeric upper bound is given in the official limits table.

## Sources
[1] SQLite Implementation Limits — https://www.sqlite.org/limits.html  
[2] SQLite Is Public Domain — https://sqlite.org/src/doc/tip/LICENSE.md  
[3] SQLite Architecture (embedded) — https://nothin.gitbook.io/computing/database/deep-dives/sqlite  
[4] PostgreSQL Licensing Terms — https://www.credativ.de/en/blog/credativ-inside/what-postgresql-licensing-terms-apply  
[5] PostgreSQL Limits (database size unlimited) — https://www.postgresql.org/docs/current/limits.html  
[6] PostgreSQL Client‑Server Architecture — https://jfrog.com/fr/community/data-science/pgbouncer-improves-postgresql-performance