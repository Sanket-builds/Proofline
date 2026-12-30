"""The Hindi review sheet, for a fluent reader.

    python scripts/hindi_sheet.py                      writes hindi-review.xlsx in the project folder
    python scripts/hindi_sheet.py apply FILE.xlsx      puts the corrections into frontend/src/hi.json

`apply` changes nothing unless every correction keeps the {gaps} of its line. Lines the app no longer has are left out and listed.
"""
import json
import re
import sys
from pathlib import Path

import yaml
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
WORDS, SHEET = ROOT / "frontend" / "src" / "hi.json", ROOT / "hindi-review.xlsx"
MONTH = re.compile(r"\{0#\} [A-Z][a-z]+ \{1#\}")
GAP = re.compile(r"\{\d#?\}")
FIX, SAY = "Corrected Hindi", "Comment"

# Words that come back in many lines. (English, what we use, other choices)
KEY_WORDS = [
    ("tender", "टेंडर", "निविदा"), ("bid", "बोली", "निविदा, प्रस्ताव"), ("award (of a contract)", "ठेका", "अनुबंध, कार्यादेश"),
    ("flag / triggered", "संकेत / संकेत मिला", "चेतावनी, झंडी"), ("can't compute", "जाँच संभव नहीं", "गणना संभव नहीं"), ("evidence", "साक्ष्य", "प्रमाण, आधार"),
    ("proof (never claimed)", "सबूत", "प्रमाण"), ("buyer (the department)", "विभाग", "ख़रीदार, क्रेता"), ("supplier", "आपूर्तिकर्ता", "सप्लायर"), ("firm", "फर्म", "कंपनी"),
    ("estimate", "अनुमानित लागत / अनुमान", "प्राक्कलन"), ("clear days", "पूरे दिन", "स्पष्ट दिन"), ("similar tenders", "मिलते-जुलते टेंडर", "समान टेंडर"), ("review tier", "स्तर", "श्रेणी, टियर"),
    ("case (saved work)", "जाँच फ़ाइल", "प्रकरण, केस"), ("repair (of data)", "सुधार", "ठीक करना"), ("source", "स्रोत", "मूल"), ("provisional", "अस्थायी", "अनंतिम"),
    ("cancelled / re-tendered", "रद्द / दोबारा निकाला गया", "निरस्त / पुनः निविदा"), ("record", "रिकॉर्ड", "अभिलेख"), ("records (in the RTI letter)", "दस्तावेज़", "अभिलेख"),
]
PAGES = {"main": "Top bar and footer", "Overview": "Overview", "Sheets": "Overview", "Explorer": "Tender Explorer", "TenderDetail": "Tender page", "Life": "Tender page: timeline", "Replay": "Evidence replay",
         "RedFlags": "Red Flags", "Words": "Word guide", "ui": "All pages", "api": "All pages", "Suppliers": "Suppliers", "Concentration": "Suppliers: buyer concentration", "Network": "Network", "Quality": "Data Quality",
         "NameLinks": "Data Quality: names", "Cases": "Investigations", "SaveDialog": "Investigations", "Compare": "Compare tenders", "Rti": "RTI page", "art": "All pages"}
FIRST = ["main", "Overview", "Sheets", "Explorer", "TenderDetail", "Life", "Replay", "RedFlags", "Words", "ui", "api"]


def matchers(words):
    """The same reading of gaps as frontend/src/lang.ts."""
    out = []
    for en in words:
        if GAP.search(en):
            test = re.sub(r"\\\{\d\\\}", "(.+?)", re.sub(r"\\\{\d\\#\\\}", r"([₹]?[\\d,.]+%?)", re.escape(en)))
            out.append((re.compile(f"^{test}$", re.S), en))
    return out


def hindi(text, words, tests):
    text = text.strip()
    if text in words:
        return words[text], [text]
    for test, en in tests:
        if m := test.match(text):
            names, used = [g[1] for g in GAP.findall(en)], [en]
            def put(g):
                inner, more = hindi(m[names.index(g[0][1]) + 1], words, tests)
                used.extend(more)
                return inner
            return GAP.sub(put, words[en]), used
    return text, []


def collect():
    """{sheet: [(where, English line)]}, each line once, in the order a reader should go."""
    from backend.app.brief import RTI, draft
    from backend.app.store import rows
    from engine.indicators import RULES
    words = json.loads(WORDS.read_text(encoding="utf-8"))
    tests, taken, out = matchers(words), set(), {}

    def add(sheet, where, texts):
        for t in texts:
            for en in (hindi(t, words, tests)[1] or [])[:1]:
                if en not in taken and not MONTH.match(en):
                    taken.add(en)
                    out.setdefault(sheet, []).append((where, en))

    samples = [draft("ocds-f5kvwu-2022_PWD_26636_1"), draft(rows("select ocid from tender where source = 'hp' and place is not null and estimate is not null order by ocid limit 1")[0]["ocid"])]
    for d in samples:
        add("1 RTI letter", "Letter", (d["before"] + "\n" + d["after"]).split("\n"))
    add("1 RTI letter", "Records to ask for", RTI["always"] + [r for x in RTI["requests"].values() for r in x["records"]])
    add("1 RTI letter", "Fee and how to send", [v for s in RTI["states"].values() for v in (s["fee"], s["how"])])
    for code, r in RULES.items():
        where = f"{code} {r['name']}"
        add("2 Checks", where, [r["name"], r["question"]] + [x["question"] for k, x in RTI["requests"].items() if k.startswith(code + ":")])
        add("2 Checks", where + ": result", [x["explanation"] for x in rows("select explanation from indicator where code = ? group by 1 order by count(*) desc", [code])])
        add("2 Checks", where + ": why and limits", [r["why"], r["formula"], *r["limitations"], r["rule"], r["rule_kind"]])
    source = {p: (ROOT / "frontend" / "src" / f"{p}.{'ts' if p == 'api' else 'tsx'}").read_text(encoding="utf-8") for p in PAGES}
    # A line belongs to the first page that holds its longest piece without a gap.
    for sheet, pages in (("3 Main screens", FIRST), ("4 Other pages", [p for p in PAGES if p not in FIRST])):
        for p in pages:
            for en in words:
                piece = max((x.strip(" .,:()“”") for x in GAP.split(en)), key=len)
                if en not in taken and len(piece) > 1 and not MONTH.search(en) and re.search(rf"(?<![A-Za-z]){re.escape(piece)}(?![A-Za-z])", source[p]):
                    taken.add(en)
                    out.setdefault(sheet, []).append((PAGES[p], en))
    out["5 Messages and terms"] = [("Months", en) for en in words if re.fullmatch(MONTH, en) and len(en.split()[1]) == 3 or en == "{0#} May {1#}"] + [("Messages, repairs and the portal's words", en) for en in words if en not in taken and not MONTH.search(en)]
    return words, tests, out, samples[0]


NAVY, PALE, YELLOW, GREY = "0B5F85", "E3F0F7", "FFF7D6", "5C7280"
THIN = Border(bottom=Side(style="thin", color="D5E1E8"))


def table(ws, head, widths):
    ws.append(head)
    for c, w in zip(ws[ws.max_row], widths):
        c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF", size=11), PatternFill("solid", fgColor=NAVY), Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[c.column_letter].width = w
    ws.row_dimensions[ws.max_row].height = 24


def row(ws, values, fill_from, widths):
    ws.append(values)
    lines = 1
    for c, w in zip(ws[ws.max_row], widths):
        c.alignment, c.border = Alignment(wrap_text=True, vertical="top"), THIN
        c.font = Font(name="Nirmala UI" if re.search("[\u0900-\u097f]", str(c.value or "")) or c.column >= fill_from else "Calibri", size=11, color=GREY if c.column == 1 and isinstance(c.value, int) else "12303F")
        if c.column >= fill_from:
            c.fill = PatternFill("solid", fgColor=YELLOW)
        lines = max(lines, sum(-(-max(len(x), 1) // max(1, int(w * 0.95))) for x in str(c.value or "").split("\n")))
    ws.row_dimensions[ws.max_row].height = min(400, 17 * lines + 5)


def make():
    words, tests, sheets, letter = collect()
    book = Workbook()
    guide = book.active
    guide.title = "Start here"
    guide.sheet_view.showGridLines = False
    guide.column_dimensions["A"].width = 4
    guide.column_dimensions["B"].width = 105
    n = sum(map(len, sheets.values()))
    text = [("Proofline: please check our Hindi", 18), ("", 11),
            ("Proofline helps citizens look at government tenders and ask for records under the RTI Act. An AI wrote this Hindi, and no person has read it yet. Your corrections go straight into the app.", 11), ("", 11),
            ("What to do", 14),
            (f"1.  Go through the sheets from left to right. There are {n:,} lines, sorted by importance. If your time is short, do “Key words”, “1 RTI letter” and “2 Checks”.", 11),
            ("2.  If a line is good, leave it alone.", 11),
            (f"3.  If it is wrong or sounds odd, type the better Hindi in the yellow column “{FIX}”. Please don't change the other columns.", 11),
            ("4.  Not sure, or have a question? Use the yellow “Comment” column.", 11), ("", 11),
            ("Please keep in mind", 14),
            ("•   Easy, everyday Hindi. A person without legal training should understand it at once.", 11),
            ("•   Nothing may accuse anyone. A “flag” (संकेत) is only a reason to look closer. It is never proof.", 11),
            ("•   Marks such as {0} or {1#} are places the app fills in: {0} with words, {1#} with a number. Keep every mark exactly as it is. You may move it to where Hindi needs it. The column “With values” shows an example.", 11),
            ("•   The RTI letter goes to a government office, so it should be correct and polite. The sheet “Whole letter” shows how it reads from start to end.", 11), ("", 11),
            ("Then save the file and send it back. Thank you!", 12)]
    for t, size in text:
        guide.append([None, t])
        c = guide.cell(guide.max_row, 2)
        c.font, c.alignment = Font(size=size, bold=size > 11, color="12303F" if size < 14 else NAVY), Alignment(wrap_text=True, vertical="top")
        guide.row_dimensions[guide.max_row].height = 28 if size > 12 else 17 * -(-max(len(t), 1) // 108) + 4

    ws, w = book.create_sheet("Key words"), [26, 28, 28, 14, 30, 34]
    table(ws, ["English", "Hindi we use", "Other choices", "Lines with it", "Better word", SAY], w)
    for en, hi, other in KEY_WORDS:
        row(ws, [en, hi, other, max(sum(h in v for v in words.values()) for h in hi.split(" / ")), None, None], 5, w)
    ws.freeze_panes = "A2"

    ws, w = book.create_sheet("Whole letter"), [70, 78]
    table(ws, ["The RTI letter in English (a real tender)", "The same letter in Hindi. To correct a line, use the next sheet"], w)
    numbered = letter["before"].split("\n") + [f"{i}. {r['text']}" for i, r in enumerate(letter["records"], 1)] + [""] + letter["after"].split("\n")
    for t in numbered:
        m = re.match(r"(\d+\. )(.*)", t)
        row(ws, [t, (m[1] + hindi(m[2], words, tests)[0]) if m else hindi(t, words, tests)[0]], 9, w)
    ws.freeze_panes = "A2"

    numbers, w = ["4", "21", "2,182", "7", "19", "5", "12", "8"], [6, 24, 58, 58, 44, 50, 28]
    for name, lines in sheets.items():
        ws = book.create_sheet(name)
        table(ws, ["No.", "Where", "English", "Hindi now", "With values", FIX, SAY], w)
        for i, (where, en) in enumerate(lines, 1):
            one = set(re.findall(r"\{(\d)#\} (?:clear day|bid|tender|award|usable award|similar tender|pair|buyer|firm|draft|change|day|contractor name|individual contractor)\b(?!s)", en))  # singular lines
            shown = GAP.sub(lambda g: "1" if g[0][1] in one else numbers[int(g[0][1])] if "#" in g[0] else "…", words[en]) if GAP.search(en) else None
            row(ws, [i, where, en, words[en], shown, None, None], 6, w)
        ws.freeze_panes, ws.auto_filter.ref = "D2", f"A1:G{ws.max_row}"
    for ws in book.worksheets[1:]:
        ws.sheet_view.zoomScale = 110
        ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
        ws.sheet_properties.pageSetUpPr.fitToPage, ws.print_title_rows = True, "1:1"
    book.save(SHEET)
    print(f"{SHEET.name}: {n:,} lines. " + ", ".join(f"{k}: {len(v)}" for k, v in sheets.items()))


def apply(path):
    if not Path(path).is_file():
        sys.exit(f"There is no file called {path}")
    words, new, wrong, notes = json.loads(WORDS.read_text(encoding="utf-8")), {}, [], []
    for ws in load_workbook(path, read_only=True, data_only=True).worksheets:
        rows_ = ws.iter_rows(values_only=True)
        head = [str(h) for h in next(rows_, ())]
        for r in rows_:
            x = {h: (str(v).strip() if v is not None else "") for h, v in zip(head, r)}
            if x.get("Better word") or x.get(SAY):
                notes.append(f"{ws.title}, “{x.get('English')}”: {x.get('Better word') or ''} {x.get(SAY, '')}".strip())
            hi, en = x.get(FIX), x.get("English")
            if not hi:
                continue
            if en not in words:
                notes.append(f"{ws.title}: the app no longer has this line, so the correction was left out: {en}")
            elif sorted(GAP.findall(hi)) != sorted(GAP.findall(words[en])):
                wrong.append(f"{ws.title}: the marks differ. Needed {' '.join(GAP.findall(words[en])) or 'none'}, found {' '.join(GAP.findall(hi)) or 'none'}: {hi}")
            elif hi != words[en]:
                new[en] = hi
    if wrong:
        sys.exit("Nothing was changed. Please fix these lines first:\n  " + "\n  ".join(wrong))
    for en, hi in new.items():
        if re.fullmatch(MONTH, en):  # a month's name is used in several lines
            old, better = (re.sub(r"\{\d#\}", "", x).strip() for x in (words[en], hi))
            words = {k: v.replace(old, better) if MONTH.search(k) else v for k, v in words.items()}
        words[en] = hi
    if new:
        WORDS.write_text(json.dumps(words, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"{len(new)} lines corrected in {WORDS.relative_to(ROOT)}." + (" Now run: npm.cmd --prefix frontend run build" if new else ""))
    if notes:
        print("To decide by hand (key words and comments):\n  " + "\n  ".join(notes))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    apply(sys.argv[2]) if sys.argv[1:2] == ["apply"] and len(sys.argv) == 3 else make()
