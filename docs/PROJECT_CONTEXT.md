# Project context and Phase 0 assessment

Read this first. It covers the 13 points of the Phase 0 assessment.

## 1. The problem
GW-1 asks for a working pipeline on real Indian procurement data, not a chart page. It must repair the files and log each fix, link differently spelled buyers and suppliers, compute published and formula-visible risk indicators, compare prices, and explain each tender in plain language. The must-show demo is a walkthrough on real tender snapshots that shows the source record and the exact formula, threshold and fields behind each flag. Opaque scores and "clean" verdicts are banned.

## 2. Our submitted solution
Proofline is an evidence layer. Its promise is "flags that know when they can't be trusted": three states, field-level lineage, a public data-quality ledger, and a replay that recalculates from the raw record. F1 to F7 are our own numbering. The problem statement does not define them.

## 3–5. Existing work, what we reuse, what we build
See [REPOSITORY_ANALYSIS.md](REPOSITORY_ANALYSIS.md). In short, we took ideas and copied no code from the listed repositories. Two pieces came from the team's own earlier prototype: the firm/person name rules (`pipeline/names.py`) and the downloaded data files.

## 6. Data and its limits
See [DATA_SOURCES.md](DATA_SOURCES.md). The limits that shape the product:
- The data ends in 2023. This is a historical explorer, not a live monitor.
- Only 23% of Assam tenders have any bidder count, and only 12% name a winner.
- No source has quantities, units or unit prices.
- No source has a district field. We search by pincode and place.

## 7–8. Architecture and schema
See [ARCHITECTURE.md](ARCHITECTURE.md) and [DATA_DICTIONARY.md](DATA_DICTIONARY.md).

## 9. User journey
Overview → choose a result count → review queue → open a tender → read the summary and evidence cards → replay the evidence → open the source record → search the tender ID on the state portal.

## 10. Risks
| Risk | What we do |
|---|---|
| A result is read as an accusation | Fixed wording on every tender, limits listed per indicator, no overall score |
| The Assam rule is applied where it doesn't reach | Limited to Assam, open method, from 1 September 2021. Everything else is "cannot compute, does not apply" |
| Bidder counts conflict | Nothing is computed. Both values are shown |
| Names of individual contractors leak | Replaced by codes before the API. A test checks this. Names inside free-text titles are not detected |
| A firm with many wins is read as suspicious | No ranking by risk, no share of a buyer's spending and no flags on the Suppliers page. It says that winning often is not a sign of wrongdoing |
| A network drawing looks like proof of a scheme | It shows counts of tenders and nothing else. Firms that bid on the same tenders are not linked to each other. Every line opens its records |
| An award gap is read as overpricing | F3 compares with the buyer's own estimate and says so. Leases and auctions can't be told apart |
| Price benchmarking is impossible with this data | Needs a GeM sample with quantities and units (see section 14) |
| The Himachal publisher's page states no licence | The OCP Data Registry lists it as CC BY 4.0. Ask CivicDataLab to confirm |

## 11. Priorities
Correct data first, then explainable checks, then replay, then breadth. More indicators are worth less than fewer that hold up to a judge's questions.

## 12. Work split for three people
| Person | Phase 2 | Phase 3 | Phase 4 |
|---|---|---|---|
| A: data | Name linking, labelled pairs | Relationship table | Docker, offline pack |
| B: analysis and API | F3 to F7, HHI, price comparison | Cases, reports, RTI text | Performance, case studies |
| C: interface | Suppliers and Price pages | Network, workspace | Accessibility, demo script |

Agree on changes to `config/` and `docs/API_DESIGN.md` before starting, because all three depend on them.

## 13. Phase 1 plan
Done. See [CHANGELOG.md](CHANGELOG.md) for what was built and [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) for what is next.

## 14. Assumptions we challenged
1. **"The 21-day rule applies to every Assam tender."** The text sits under Open Competitive Bidding and began on 1 September 2021. The earlier prototype applied it to all methods. This version does not.
2. **"The bid list is right, so use it when counts conflict."** CPPP matches the bid list in all 259 disputed tenders we could check. But CPPP collects from the same state portals, so that is not independent proof. We follow the brief and refuse to compute. The cost is real: 646 Assam tenders list exactly one bid and none of them is judged.
3. **"More flags mean more insight."** 7,952 tenders fall under 21 days, two thirds of those checked. That is a finding about practice in general, not a list of suspects. F2b exists to rank within it: 854 trigger both.
4. **"We can benchmark prices."** Not with Assam or Himachal data. Estimated values of different works are not comparable prices.
5. **"Splink will match the names."** It needs several fields, and bidders here have only a name. Clear rules did better and can be explained. RapidFuzz is used for edit distance only.
6. **"OCP #131 has the amendments."** It has none. They were in our main Assam file all along. OCP #131 turned out to be useful as an independent check on them.
7. **Tools dropped.** Polars and pandas add nothing over DuckDB here. ECharts, Cytoscape and shadcn/ui were not needed either: the few charts, the network and the components are small enough to write directly.
