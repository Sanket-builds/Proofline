# Architecture

```
data/raw  ──►  pipeline/normalize.py  ──►  Parquet  ──►  backend (DuckDB)  ──►  React
                      │                      ▲                 │
                      ▼                      │                 │ replay: same normalise + engine code,
               engine/indicators.py ─────────┘ ◄───────────────┘ run again from the raw record
                      ▲
               config/indicators.yaml
```

One Python process serves the API and the built site. There is no database server, no queue and no outside service.

## Decisions
| Decision | Why | Cost |
|---|---|---|
| Parquet files read by in-memory DuckDB | No server, fast filters, easy to inspect | Read-only |
| Saved cases in one SQLite file (`data/cases.sqlite`) | Part of Python, safe with several writers, survives a data rebuild | One computer only. Sharing cases would need accounts |
| Change log where each entry carries the hash of the one before | An edit to one entry shows | Someone who can rewrite the whole file can rebuild it. It proves care, not innocence |
| Notes and titles are logged only as a hash | Deleting a case removes what was written in it | The log can't show old wording |
| One normaliser used by both pipeline and replay | A replay really starts from the raw record | A bug in it affects both, so `tests/test_data.py` recalculates F1 and F2a for Assam, F3 and F7 with separate code |
| Thresholds only in `config/indicators.yaml` | One place to change and to cite | Any edit means a pipeline rerun. Replay reports a mismatch until then |
| Raw record stored with its SHA-256 | A changed record is noticed | The hash is of our sorted JSON copy, not the publisher's bytes. The whole source file is hashed too |
| Flat folders, not the deeper tree in the brief | About fifteen Python files do not need twenty folders | Split a file when it gets hard to read |
| No calculations in the frontend | One source of truth | None |

## Pipeline stages (`pipeline/run.py`)
1. Fingerprint the source files.
2. Stream records, clean them, log each change. Stop on a duplicate ID, or if any Assam date fits only the usual year-month-day order.
3. Match OCP 131 and CPPP by exact tender ID. Log what differs.
4. Link the spellings of each firm and buyer, with the rule behind each link. Give individuals a code.
5. Match cancelled tenders to the ones that replaced them.
6. Build comparison groups.
7. Run the indicators and store inputs, calculation, explanation and fingerprint.
8. Swap the finished folder in. A failed run leaves the old data in place.

## Replay
The eight steps come from the stored calculation. Alongside them, `verify` hashes the stored record, cleans it again, rebuilds the comparison group, recalculates, and compares fingerprints. It proves the result follows from the record and the rules. It does not prove the record is true.

## Measured on the build laptop
47,460 tenders. Data build: 77 to 109 seconds. Processed data: 40 MB. Server memory: about 110 MB. Search: about 0.13 to 0.18 seconds. Replay: about 0.2 seconds.

## Security and privacy
- Every query uses bound parameters. All inputs have length or range limits.
- Tender data is read-only. Only saved cases can be written, and there is no login. The server answers only to `127.0.0.1` and `localhost` (`PROOFLINE_HOSTS`), sends no cross-site permission and accepts only JSON, so other web pages can't read or change cases. Do not open it to a network.
- RTI drafts leave blanks for the applicant's name and address. The app never asks for them.
- Names judged to be individuals become "Contractor C-n" before they leave the API. Contact fields are withheld.
- Judging firm or person is rule-based and can be wrong. Names inside titles and descriptions are not detected.
