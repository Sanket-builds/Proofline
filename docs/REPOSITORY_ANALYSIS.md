# Repository analysis

Each repository was cloned to `D:\Incursion\reference_repos` and read at the commit shown. No code was copied from any of them. Findings come from reading the code; we did not run these projects.

| Repository (commit) | Licence | Data | Verdict |
|---|---|---|---|
| aditya110306/procurement-explorer (217c321) | None, so no reuse | Synthetic | Ideas only |
| abcde-stack/tender-watch (9567d3b) | MIT | Real CPPP mirror, not in the repo | Best reference for the pipeline |
| adwaith5902/gem-procurement-anomaly-detection (3132c5b) | MIT | Claims 454,568 GeM contracts, not in the repo | Method reference for prices |
| victorisaacchinta-eng/procurement-pilot-sih and its Devpost page (cb75bc0) | MIT | Simulated registries, labelled as such | Audit-log idea |
| procurement-intelligence/procurement-intelligence-platform (610bb34) | MIT | Synthetic | Not suitable |
| CompNet/Pang (cc583d7) | README says GPL, no licence file | Graph benchmarks | Future reading |
| open-contracting/cardinal-rs (4dcfe44) | MIT | None, it is a tool | Definitions we follow |

## What each one really does
**The aditya110306 procurement explorer.** Node, Express and React. About 300 seeded tenders with the anomaly flags already set in the seed. It has a weighted 0 to 100 risk score, random case status and assignees, and a scripted "AI assistant". The case-board layout is a useful idea for Phase 3.

**tender-watch.** DuckDB to Parquet to Streamlit, with staged SQL, value-quality tiers and a provenance note. The source licence is marked "to confirm". Its name cleaning removes words like "constructions" and "india", which risks merging different firms. It has a weighted risk score, which we avoid.

**gem-procurement-anomaly-detection.** HHI per ministry, price outliers by interquartile range on log unit price, and near-duplicate clusters. It uses brand in place of vendor, and brand is missing in about 44% of rows. Its main scraper solves CAPTCHAs with OCR. **We must not use that scraper.**

**procurement-pilot.** Bid-compliance checks with a 0 to 100 score and an audit log where each entry carries the hash of the one before. That log is a good pattern for Phase 3 cases.

**procurement-intelligence-platform.** Finds leakage in company invoices using Isolation Forest, XGBoost and SHAP. Its reported F1 score of 0.98 is on synthetic data. Several modules are stubs. It is a black-box score, which the brief rules out.

**Pang.** Finds patterns in labelled graphs. We have no fraud labels, so it does not apply now.

**cardinal-rs.** Open Contracting's own red-flag tool. It needs well-formed OCDS, and most of its indicators need bid prices, which Assam does not publish. We follow its R018 and R003 definitions and state where we differ.

## Reused, adapted, original
- **Ideas adopted:** DuckDB with Parquet and provenance notes (tender-watch), indicator definitions (Cardinal).
- **Built by us:** the date and count repair with a ledger, three-state results with reasons, rule applicability, Evidence Replay, the CPPP cross-check and the interface.

## Libraries
Backend: FastAPI, Uvicorn, DuckDB, PyArrow, ijson, openpyxl, PyYAML, pytest, HTTPX. Frontend: React, React Router, TanStack Query, Tailwind CSS, Lucide, Vite, Vitest, Testing Library, and the Anek Latin and Public Sans fonts. Check each licence before publishing a packaged build.
