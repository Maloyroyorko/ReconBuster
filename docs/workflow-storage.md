# M06 — Workflow state and local SQLite storage

Owner: **Maloy Roy Orko — Web Security Insights**

The [local store](../src/reconbuster/storage.py) is a bounded, deterministic
**synthetic fixture persistence component**. It does not run reconnaissance,
resolve targets, launch adapters, interpret commands, handle credentials,
or determine authorization. Its only task is a validated M05 v2 fixture record.

## Workspace layout and database

A caller supplies an existing private local directory owned by the current
Linux user (mode 0700 recommended). A validated opaque fixture project key
becomes one child directory (0700) and one SQLite database (0600):

```text
private-root/
  fixture-project-alpha/
    fixture-state.sqlite3
  fixture-project-beta/
    fixture-state.sqlite3
```

The project key and task keys use the M05 synthetic label grammar; path
separators, traversal and real target strings are rejected. Roots, project
directories, databases and existing journal sidecars are checked for ownership,
type, restrictive permissions and, for files, single link count. Symlinks and
hardlinked databases are rejected. The root's ancestors and same-UID activity
are trusted; this is not a sandbox against a malicious local account or
concurrent hostile filesystem replacement. Store data is unencrypted local
fixture metadata; never commit workspace/database/sidecar files.

The database contract uses SQLite application ID 0x52424336, schema version 1,
three tables and a project identity row. Unknown versions or schema objects
are rejected, not migrated implicitly. On open, the store checks the schema,
project marker, journal mode, and SQLite quick_check, and validates all stored
records and task links. Foreign keys are enabled and trusted schema is disabled.
The store uses DELETE rollback journaling, FULL synchronous writes, bound
parameters, and BEGIN IMMEDIATE transactions. WAL/SHM files are unsupported.
The fixture store is bounded to 1,000 tasks/observations and M05 record size;
full validation on operations deliberately favors correctness over throughput.

## State and identity

| Table | Purpose |
| --- | --- |
| workspace | Binds the database to exactly one project key. |
| tasks | Deterministic task ID, fixture task key, canonical v2 input, input SHA-256, pending/completed state and optional completed observation ID. |
| observations | Canonical v2 records keyed by the M05 observation ID. |

A task ID uses type-prefixed SHA-256 of compact sorted ASCII JSON containing
identity_version 1, project key and task key. Whitespace/key order differences
in input JSON produce the same canonical input. Reusing a task key with a
different input is a conflict, including changed labels; stage a new explicitly
named fixture task for a distinct input instead.

```text
validated fixture -> stage (pending)
                         |
                  process_next
                         |
          BEGIN IMMEDIATE transaction
              upsert observation
              mark task completed
                     COMMIT
                         |
                completed (permanent)
```

Selection is sorted by deterministic task ID. The observation upsert and
completion are one transaction: exceptions or abrupt process termination
before commit roll back both writes. Reopen retains committed tasks and
pending work; only pending tasks are selected. No persistent running state,
worker network, adapter callback or task dependency graph exists.

Distinct completed tasks may point to the same semantic observation. Replay
does not create duplicate completed tasks; identical semantic observation
IDs produce one record. For repeated observation identities, the store
retains the most restrictive supplied classifications field-by-field, checks
that non-classification semantics agree, and rejects a conflict. This is
per-observation merging, not global asset/evidence correlation (M20).
The snapshot validates that each completed task references an existing matching
record, labels do not weaken a completed input, and no orphan observation is
present. Canonical input hashes detect inconsistency, not authenticated tampering.

## Public fixture interface

- `ProjectStore(root, project_key)`: open/init a private project store, preferably
  with a context manager.
- `stage(task_key, record_text)`: validate canonical v2 metadata; return stable
  task ID. M05 legacy migration is explicit and separate.
- `process_next()`: atomically persist a pending fixture record; return completed
  TaskState, or None when drained. No external action occurs.
- `snapshot()`: immutable ordered tasks and observations from one validated
  transaction.
- `close()`: close the connection.

This stage deliberately assumes ordinary trusted local filesystem use and
one logical fixture workflow, not a distributed scheduler, hardened evidence
vault, crash-proof hardware guarantee, authentication or encryption. SQLite
transaction recovery is tested with both exception rollback and a deterministic
abrupt local Python subprocess exit before commit. It is not a power-loss test.

## Testing

Run from the repository root:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

Tests use temporary private directories and synthetic records. They cover
reopening, replay, interrupted writes, deterministic ordering, two project
databases, classification dominance, schema/identity corruption, path and
permission checks and no ordinary workflow egress. The locked Kali fixture
retains the same image/package inventory and read-only filesystem, read-only
checkout, dropped capabilities and disabled network. A bounded 32 MiB
noexec/nosuid/nodev temporary filesystem at /tmp is added solely for SQLite
test files and automatic cleanup; no data is stored on the host by CI tests.

M07 adapter contracts remain a subsequent separately authorized gate.
