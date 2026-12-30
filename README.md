<div align="center">

<img src="docs/images/logo.svg" alt="Proofline logo" width="88" height="88">

# Proofline

**An evidence-first explorer for Indian public tenders**

[![Tests](https://github.com/AtharvaError/Proofline/actions/workflows/tests.yml/badge.svg)](https://github.com/AtharvaError/Proofline/actions/workflows/tests.yml)
![Python 3.14](https://img.shields.io/badge/Python-3.14-3776ab?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![DuckDB](https://img.shields.io/badge/Data-DuckDB-fff000?logo=duckdb&logoColor=black)
![React 19](https://img.shields.io/badge/Web-React_19-149eca?logo=react&logoColor=white)

[Features](#features) • [Checks](#the-six-checks) • [Get started](#get-started) • [Tour](#a-three-minute-tour) • [Architecture](#architecture) • [Limitations](#data-and-limitations) • [Documentation](#documentation)

<img src="docs/images/tender.png" alt="A tender in Proofline: four clear days to bid against a 21-day rule, with the calculation shown and conflicting bid counts marked" width="100%">

</div>

Proofline repairs messy public procurement records, runs six checks with visible formulas on them, and lets anyone replay each result from the source record. It covers **47,460 tenders** from Assam and Himachal Pradesh, published between 2012 and May 2023.

When the data is missing or contradicts itself, Proofline says so instead of guessing.

> [!IMPORTANT]
> Risk indicators are not proof of corruption. Proofline gives no overall score, and a tender with no triggered indicator is never described as clean.

## Features

- **Replayable evidence.** Every result opens into its raw fields, repairs, formula and threshold, then is recalculated from the stored source record.
- **Three honest answers.** Each check returns *triggered*, *not triggered* or *cannot compute*, with the reason.
- **Public repair log.** Every changed value is listed with its original and the rule behind the change.
- **Review tiers.** Written rules, not a score, decide which tenders to look at first.
- **Pattern discovery.** Find related project families, differing bidder evaluations, and cancelled tenders that were issued again.
- **What-if analysis.** See which corrected count, date or amount would change a finding.
- **Investigation workspace.** Save cases, review documents, compare bills of quantities (BOQs), and make corrections that can be reversed.
- **RTI drafts.** Turn a finding into a neutral Right to Information request.
- **English and Hindi**, on every page.

## The six checks

| Check | Triggers when | Triggered | Cannot compute |
|---|---|---:|---:|
| **F1** Single bid | Only one bid was received | 157 | 38,650 |
| **F2a** Under 21 clear days to bid | An open Assam tender from 1 September 2021 gave fewer than 21 clear days | 7,952 | 35,629 |
| **F2b** Unusually short bidding window | The window is in the shortest 5% of similar tenders | 2,976 | 7,165 |
| **F3** Award far from estimate | The award-to-estimate ratio is an outlier among similar tenders | 327 | 40,166 |
| **F4** One firm wins most | The winner took over 40% of the buyer's award value that year, with at least two wins | 17 | 39,419 |
| **F7** Cancelled or re-tendered | The record shows a cancellation or re-tender | 3,480 | 34,241 |

"Cannot compute" includes tenders a check does not apply to. Formulas, sources and limits are in the [indicator specifications](docs/INDICATOR_SPECIFICATIONS.md), and thresholds live only in [`config/indicators.yaml`](config/indicators.yaml).

## Get started

### Prerequisites

- Windows with PowerShell
- [Git](https://git-scm.com/downloads)
- [Python 3.14](https://www.python.org/downloads/)
- [Node.js 22 or newer](https://nodejs.org/)

### 1. Get the code

```powershell
git clone https://github.com/AtharvaError/Proofline.git
cd Proofline
```

### 2. Install the dependencies

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
```

### 3. Build the data and website

The tender files are not in Git. The first command downloads about 188 MB and checks each file's fingerprint. The data build then takes about two minutes.

```powershell
.\.venv\Scripts\python.exe scripts\fetch_data.py
.\.venv\Scripts\python.exe -m pipeline.run
npm.cmd --prefix frontend run build
```

> [!TIP]
> For a quick trial, add `--sample 400` to the pipeline command to read only 400 records per source. The site then shows a "test build" banner.

### 4. Start Proofline

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --port 8766
```

Open <http://127.0.0.1:8766>. From here on, only links to outside sources need the internet.

> [!WARNING]
> Proofline has no login. Run it only on your own computer and do not expose it to a network.

To carry the demo to another laptop with Docker, follow the [offline demo guide](docs/OFFLINE_DEMO.md).

## A three-minute tour

1. On the **Overview**, press **Open this tender** to see a road repair with 4 clear days to bid, where the rule asks for 21.
2. Press **Replay evidence** and step from the raw date, `2022-17-08`, to the result.
3. Press **Show other checks** and open **Single bid**. One field says 5 bidders and the bid list has 1, so Proofline refuses to judge.
4. Press **See source record** to see the exact lines used.
5. Open **Data Quality** to browse every repair and its reason.

Go further with the [case studies](docs/CASE_STUDIES.md) or the [17 Offices investigation walkthrough](docs/INVESTIGATION_UPGRADE.md).

## Architecture

```mermaid
flowchart LR
    raw[Source files] --> pipeline[Pipeline<br>clean, link, log]
    rules[Rules in config] --> engine[Indicator engine]
    pipeline --> engine
    engine --> parquet[(Parquet)]
    parquet --> api[FastAPI + DuckDB]
    api --> web[React website]
    api <--> cases[(Saved cases<br>SQLite)]
    api -. replay from raw record .-> engine
```

One Python process serves the API and the website. There is no database server or outside service. The website displays results and never calculates them.

| Folder | Contents |
|---|---|
| [`config/`](config) | Indicator rules, review tiers, data sources and RTI wording |
| [`pipeline/`](pipeline) | Reads, cleans and links the raw files, then writes Parquet |
| [`engine/`](engine) | The six indicator calculations |
| [`backend/`](backend) | API, replay, discovery, saved cases and RTI drafts |
| [`frontend/`](frontend) | React website |
| [`labels/`](labels) | Name pairs and accuracy results for firm matching |
| [`tests/`](tests) | Engine, pipeline, data and API tests |
| `data/` | Raw files, processed data and saved cases. Not in Git |

## Development

Keep the server running, then start the website with live reload:

```powershell
npm.cmd --prefix frontend run dev
```

Run both test suites before merging:

```powershell
.\.venv\Scripts\python.exe -m pytest
npm.cmd --prefix frontend test
```

Tests that need the full data build skip themselves when it is missing. GitHub Actions has no data, so it runs only the others.

> [!NOTE]
> Restart the server after rebuilding the data. Saved cases live in `data/cases.sqlite` and uploaded documents in `data/documents/`, so back up both. Optional settings are listed in [`.env.example`](.env.example).

## Data and limitations

| Source | Used for | Licence |
|---|---|---|
| [Assam tenders](https://www.data.gov.in/catalog/assam-public-procurement-data), via CivicDataLab | 43,669 tenders | ODbL 1.0 |
| [Himachal Pradesh health procurement](https://data.open-contracting.org/en/publication/77), via CivicDataLab | 3,791 tenders | CC BY 4.0, as listed by the OCP Data Registry |
| [CPPP contract winners](https://huggingface.co/datasets/shreyamm/cppp-contract-winners), Netalink open data | Comparing bidder counts | CC BY 4.0 |
| [OCP publication 131](https://data.open-contracting.org/en/publication/131) | Cross-checking cancellations | Government Open Data License - India |

- **Historical, not live.** The data ends in May 2023 and does not hold every tender in either state.
- **No unit prices.** No source gives quantities or unit prices, so awards are compared with the buyer's own estimate.
- **Provisional links.** Supplier identities and project families are matched by rules and can be wrong. F4 depends on them.
- **Hindi needs review.** The translation was written by an AI and has not yet been checked by a fluent reader.
- **Offline package.** The Docker image has not yet been tested on a clean machine.

See [data sources](docs/DATA_SOURCES.md) for the exact files, fingerprints and known gaps.

## Documentation

| Topic | Guides |
|---|---|
| **Understand** | [Project context](docs/PROJECT_CONTEXT.md) · [Architecture](docs/ARCHITECTURE.md) · [Repository analysis](docs/REPOSITORY_ANALYSIS.md) · [Roadmap](docs/DEVELOPMENT_ROADMAP.md) |
| **Data and method** | [Data sources](docs/DATA_SOURCES.md) · [Data dictionary](docs/DATA_DICTIONARY.md) · [Indicators](docs/INDICATOR_SPECIFICATIONS.md) · [Name linking](docs/NAME_LINKING.md) · [Network](docs/NETWORK.md) |
| **Use** | [Investigations](docs/INVESTIGATION_UPGRADE.md) · [Cases and RTI](docs/CASES_AND_RTI.md) · [API](docs/API_DESIGN.md) · [Hindi](docs/HINDI.md) · [Accessibility](docs/ACCESSIBILITY.md) |
| **Present** | [Three-minute pitch](docs/PITCH.md) · [Case studies](docs/CASE_STUDIES.md) · [Offline demo](docs/OFFLINE_DEMO.md) |

---

<div align="center">

Built by **Team Natkhats** for Incursion 2027 · Track: Glass Wall · Problem GW-1, Public Procurement Integrity & Price-Anomaly Explorer

</div>
