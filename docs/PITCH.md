# Three-minute pitch

Written to be spoken. Put it in your own words. If your slot is shorter, use the one-minute version at the end.

**Before you start:** start the demo, then open three tabs.
- Tab 1: <http://127.0.0.1:8766/tenders/ocds-f5kvwu-2022_PWD_26636_1>
- Tab 2: <http://127.0.0.1:8766/tenders/ocds-kjhdrl-2019_PWD_30260_2>
- Tab 3: on Tab 1, press "Save to a case" and create a case called "Guwahati roads". Open the case, press "RTI drafts", and leave that page open.

Speakers are A (purpose), B (demo) and C (method). One person can do all three.

| Time | Speaker | On screen | Say |
|---|---|---|---|
| 0:00 | A | Tab 1, top of the page | "In August 2022, Assam's roads department asked for bids to repair three damaged roads in Guwahati. Three crore rupees of work. By the dates on the portal, bidders had four clear days. The state's rule asks for twenty-one." |
| 0:20 | A | Same | "Is that corruption? We don't know. And a tool that says it knows is not one you should trust. Proofline shows what a public record can prove, and where it stops." |
| 0:35 | B | Press **Replay evidence** on "Under 21 clear days to bid" | "This is the difference. Any result can be replayed from the original record." |
| 0:45 | B | Step 3, Cleaning and repairs | "Look at the published date in the source: year 2022, month seventeen. There is no month seventeen, so this file writes the day before the month. We fix it, and we write down that we fixed it." |
| 1:00 | B | Step 6, Calculation. Then open the green bar | "Here is the sum. And this bar means it was just worked out again from the source, and it matches." |
| 1:15 | B | Close. Press **Show other checks**, then "Single bid" | "Now the part we are proudest of. The bid list has one bid. Another field says five. It would be easy to shout 'single bidder'. We don't. The sources disagree, so the tool says: can't compute." |
| 1:40 | B | Tab 2, "Single bid" | "Here the flag is right: one bid. But look at the title. The lifts are made by KONE, and the one bid came from KONE. A risk score would have hidden that. Evidence shows it." |
| 2:00 | C | Overview | "We did this for 47,460 real tenders from Assam and Himachal Pradesh. Six open checks. Three possible answers. No overall score, and we never call a tender clean." |
| 2:20 | C | Data Quality | "Every repair is public. In 5,592 tenders the state's own file gives two different bidder counts." |
| 2:35 | A | Tab 3, the draft | "And when something needs asking, Proofline drafts the RTI request. It asks for records and makes no accusation." |
| 2:45 | A | Stay | "It can't yet compare unit prices, because no source gives quantities. That is our next step. Proofline doesn't tell you who is corrupt. It tells you what to ask, and shows you why. Thank you." |

The words take a little over two minutes at a normal pace, which leaves time for the clicks. **Time it aloud, because that is only a word count.**

## If something goes wrong
- **The page does not load.** Keep talking and start the demo again. The first 35 seconds need only your voice.
- **You run late.** Skip Data Quality, then Tab 2.
- **You lose your place.** Say: "Every result can be replayed from its source." Then open Tab 1.

## One-minute version
> "By portal dates, bidders for this road repair in Guwahati had four clear days. The state's rule asks for twenty-one. Is that corruption? We don't know, and a tool that says it knows is not one you should trust.
>
> Proofline repairs messy public tender records, runs six open checks on 47,460 of them, and lets you replay any result from the original record. When the sources disagree, it refuses to guess. On this same tender, one field says five bidders and the bid list has one. So it says: can't compute.
>
> It gives no score and accuses no one. It tells you what to ask, shows you why, and drafts the RTI request."

## Answers to hard questions
| Question | Answer |
|---|---|
| Two thirds of the Assam tenders you checked fail the 21-day rule. Is the state breaking the law, or is your check wrong? | "Neither. The rule counts from the latest advertisement, and our data only has the portal date. By portal dates, 7,952 of 11,831 gave fewer than 21 clear days. That is a question about common practice, not a list of suspects. A second check compares each tender with similar ones to find the unusual ones." |
| A journalist could do this in Excel. What have you built? | "Excel would go wrong at the first step, because the file writes dates day before month. We repair the data, log every change, refuse to guess when it conflicts, and let you replay any result. The filter is the easy part." |
| Your single-bid check can't judge 81% of tenders. Isn't it useless? | "Mostly the source has no bidder count. We show the gap, because it is a finding: nobody can check competition on those tenders from this data." |
| How do you know the calculations are right? | "Separate test code works them out again from the raw files: every Assam tender for five of the six checks, and the cut-offs of sample groups for the sixth. That proves the arithmetic, not that the source is true." |
| Did AI build this? | "We used an AI assistant heavily to write code, and we'll show you any part. The checks themselves use no AI. They are fixed formulas in one settings file." **Change this to match how you really worked.** |
| How accurate is the name matching? | "On 36,153 companies with different registration numbers it wrongly joined 7 pairs. For small local firms our labels are still AI drafts, so everything that rests on them is marked provisional. That includes one check, on firms that win most of a buyer's money." |
| How much corruption did you find? | "None, and we don't claim to. We found questions worth asking. One sewage plant went out three times: no bids, then the lowest rate was too high, then awarded at 8.8% above the estimate." |
| Where should an officer start? | "Tenders to review first. Tier A has two or more independent flags, Tier B has one. Two checks on the same dates count once. It is a written rule, not a score." |
| Your slide says 13 of 38 buyers are highly concentrated. | "That was our first count. After joining firm spellings and leaving out unusable values, it is 12 of 39 in Assam." |
| The title says price anomaly. Where are the prices? | "We compare each award with the buyer's own estimate and flag 327 that are far off. No source gives quantities, so we can't compare unit prices, and we say so." |
| CivicDataLab already has an Assam explorer. Why yours? | "We build on their data and credit them. We add results you can replay, a public log of data faults, and RTI drafts." |
| The data ends in 2023. Who would use it? | "Journalists, RTI applicants and auditors looking back. It is not a live monitor. New files in the same format can go through the same pipeline." |
| Have you read the rule itself? | "We read it as quoted in a High Court judgment." **Check the official gazette before the event, then change this answer.** |

**The safe line for anything else:** "We don't know that from this data, and the tool says so."

## Don't say
"Corrupt", "fraud", "violated the rule", "clean" or "suspect" about any tender or firm. The full list is in [CASE_STUDIES.md](CASE_STUDIES.md).

`tests/test_cases.py` fails if a figure on this page stops matching the data.
