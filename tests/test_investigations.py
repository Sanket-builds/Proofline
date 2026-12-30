"""Saved cases, briefs and RTI drafts. Every test uses its own empty case file, never the real one."""
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("fastapi")
from tests.test_api import api, get  # noqa: E402  isort:skip  (first: it skips this file when the data is not built)
from backend.app import brief, cases  # noqa: E402
from backend.app.store import one, rows  # noqa: E402

ROAD, PLANT, LIFT = "ocds-f5kvwu-2022_PWD_26636_1", "ocds-f5kvwu-2021_UDD_21694_2", "ocds-kjhdrl-2019_PWD_30260_2"


@pytest.fixture(autouse=True)
def own_file(tmp_path, monkeypatch):
    monkeypatch.setattr(cases, "FILE", tmp_path / "cases.sqlite")


def send(method, path, expected, **body):
    r = api.request(method, path, json=body or None)
    assert r.status_code == expected, r.text
    return r.json()


def new(*saved, title="Synthetic case"):
    case = send("POST", "/api/cases", 201, title=title)["id"]
    for ocid, code in saved:
        send("POST", f"/api/cases/{case}/items", 201, ocid=ocid, code=code)
    return f"/api/cases/{case}"


def test_save_note_status_and_read_back():
    case = new((ROAD, "F2a"), (ROAD, "F2a"), (LIFT, ""))
    send("PATCH", case, 200, status="REVIEWING", note="  First look  ")
    c = get(case)
    assert (c["status"], c["note"], len(c["tenders"])) == ("REVIEWING", "First look", 2)
    road = c["tenders"][0]
    assert [e["code"] for e in road["evidence"]] == ["F2a"] and "4 clear days" in road["evidence"][0]["saved"]["explanation"] and not road["evidence"][0]["changed"]
    send("PATCH", f"{case}/items/{road['evidence'][0]['id']}", 200, note="Ask for the press notice")
    assert get(case)["tenders"][0]["evidence"][0]["note"] == "Ask for the press notice"
    send("DELETE", f"{case}/items/{road['item']['id']}", 200)  # the tender takes its evidence with it
    assert [t["ocid"] for t in get(case)["tenders"]] == [LIFT]
    assert get("/api/cases")[0]["tenders"] == 1


def test_bad_requests_change_nothing():
    case = new()
    for body in ({"title": "   "}, {"title": "x" * 121}, {}, {"title": "ok", "extra": 1}):
        send("POST", "/api/cases", 422, **body)
    send("PATCH", case, 422, status="GUILTY")
    send("POST", f"{case}/items", 404, ocid="none")
    send("POST", f"{case}/items", 422, ocid=ROAD, code="F9")
    other = new((LIFT, ""))
    send("DELETE", f"{case}/items/{get(other)['tenders'][0]['item']['id']}", 404)  # another case's entry
    for path in ("", "/brief", "/rti"):
        get(f"/api/cases/999{path}", 404)
    assert len(get("/api/cases")) == 2 and get(case)["tenders"] == []


def test_a_changed_result_is_pointed_out():
    case = new((ROAD, "F2a"))
    with sqlite3.connect(cases.FILE) as con:
        con.execute("update items set fingerprint = 'old', explanation = 'Old words' where code = 'F2a'")
    con.close()
    e = get(case)["tenders"][0]["evidence"][0]
    assert e["changed"] and e["saved"]["explanation"] == "Old words" and "4 clear days" in e["current"]["explanation"]


def test_the_log_shows_tampering():
    case = new((ROAD, "F2a"))
    assert get(case)["log_check"] == {"ok": True, "entries": 3, "broken_at": None}
    con = sqlite3.connect(cases.FILE)
    con.execute("update log set action = 'Tender removed' where id = 2")
    con.commit()
    con.close()
    assert get(case)["log_check"] == {"ok": False, "entries": 3, "broken_at": 2}


def test_deleting_a_case_removes_its_words_but_keeps_the_log():
    case = new((ROAD, ""), title="Private title words")
    send("PATCH", case, 200, note="Private note words")
    send("DELETE", case, 200)
    get(case, 404)
    con = sqlite3.connect(cases.FILE)
    assert con.execute("select count(*) from items").fetchone()[0] == 0
    log = str(con.execute("select * from log").fetchall())
    con.close()
    assert "Case deleted" in log and "Private" not in log
    assert get(new())["log_check"]["ok"]


def test_two_writers_do_not_break_the_log():
    case = new()
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda i: send("PATCH", case, 200, note=f"note {i}"), range(18)))
    assert get(case)["log_check"] == {"ok": True, "entries": 19, "broken_at": None}


def test_other_web_pages_cannot_write():
    assert api.post("/api/cases", content='{"title": "x"}', headers={"content-type": "text/plain", "origin": "https://evil.example"}).status_code == 403
    assert "access-control-allow-origin" not in api.options("/api/cases", headers={"origin": "https://evil.example", "access-control-request-method": "POST"}).headers
    assert api.get("/api/cases", headers={"host": "evil.example"}).status_code == 400
    assert get("/api/cases") == []


def some(code, state, reason=None, n=3):
    return [r["ocid"] for r in rows("select ocid from indicator where code = ? and state = ? and reason is not distinct from ? order by hash(ocid) limit ?", [code, state, reason, n])]


def sample():
    """Tenders covering every kind of result, in both states."""
    kinds = rows("select distinct i.code, i.state, i.reason from indicator i")
    return list(dict.fromkeys(o for k in kinds for o in some(k["code"], k["state"], k["reason"], 2)))


def test_every_line_of_a_brief_names_its_source():
    case = {"id": 1, "title": "x", "status": "TO_REVIEW", "note": "", "updated": ""}
    b = brief.brief(case, [{"ocid": o, "code": "", "note": ""} for o in sample()])
    assert len(b["tenders"]) > 15 and "not proof of corruption" in b["notice"]
    for t in b["tenders"]:
        assert t["facts"] and t["sources"]
        placed = [x["code"] for part in ("checks", "statistics", "missing", "unresolved") for x in t[part] if "code" in x]
        skipped = {r["code"] for r in rows("select code from indicator where ocid = ? and reason = 'NOT_APPLICABLE'", [t["ocid"]])}
        assert sorted([*placed, *skipped]) == sorted(brief.RULES)  # no check is left out, triggered or not
        for part in ("facts", "checks", "statistics", "missing", "unresolved", "questions", "sources"):
            assert all(x["text"].strip() and x["source"].strip() for x in t[part])


def test_rti_drafts_ask_for_records_and_make_no_claims():
    claims = re.compile(r"\b(why|when|whether|how many|flag|suspicio|irregular|corrupt|fraud|violat|breach|risk|indicator|Proofline)", re.I)
    config = [r for v in brief.RTI["requests"].values() for r in v["records"]] + brief.RTI["always"]
    assert not [r for r in config if claims.search(r) or "?" in r]
    for o in sample():
        d, title = brief.draft(o), one("select title from tender where ocid = ?", [o])["title"]
        text = (d["before"] + d["after"]).replace(title, "")
        assert not claims.search(text), claims.search(text)
        assert "section 6(1)" in text and "[your full name]" in text and d["fee"].startswith("Rs 10") and d["records"]
        assert len({r["text"] for r in d["records"]}) == len(d["records"])


def test_rti_records_follow_from_the_checks():
    asked = lambda o: " ".join(r["text"] for r in brief.draft(o)["records"])  # noqa: E731
    assert "approving the bidding period" in asked(ROAD) and "accept a single bid" not in asked(ROAD)  # its counts conflict
    assert "accept a single bid" in asked(LIFT) and "Form A" in brief.draft(LIFT)["how"]
    assert "cancelling or re-tendering" in asked(PLANT)


def test_contractor_names_stay_out_of_briefs_and_drafts():
    for r in rows("""select t.ocid, n.name_raw from award a join tender t using (ocid) join name n on n.name_raw = a.name_raw and n.source = t.source
                     where n.kind = 'person' and length(n.name_raw) > 8 order by hash(t.ocid) limit 12"""):
        case = new((r["ocid"], "F1"))
        for path in ("", "/brief", "/rti"):
            assert r["name_raw"].lower() not in api.get(case + path).text.lower()


def test_compare_lines_up_the_same_rows_for_every_tender():
    calls = [f"ocds-f5kvwu-2021_UDD_21694_{n}" for n in (1, 2, 3)]
    c = get(new(*((o, "") for o in calls), (LIFT, "F1")) + "/compare")
    table = {r["label"]: r["cells"] for p in c["parts"] for r in p["rows"]}
    assert [t["ocid"] for t in c["tenders"]] == [*calls, LIFT] and all(len(cells) == 4 for cells in table.values())
    assert [x["text"] for x in table["Clear days to bid"]] == ["56", "12", "22", "16"]
    assert [x["text"] for x in table["Bids recorded"]] == ["Not recorded", "2 or 3. The sources disagree", "1 or 3. The sources disagree", "1"]
    assert [x["text"] for x in table["Award against estimate"]] == ["Not recorded", "Not recorded", "108.8%", "98.0%"]
    assert len({x["text"] for x in table["Compared with"][:3]}) == 1 != len({x["text"] for x in table["Compared with"]})
    assert {r["label"] for r in c["parts"][1]["rows"]} == {r["name"] for r in brief.RULES.values()}
    assert [x["state"] for x in table["Single bid"]] == ["CANNOT_COMPUTE"] * 3 + ["TRIGGERED"]


def test_compare_works_for_every_kind_of_tender_and_hides_names():
    c = brief.compare({"id": 1, "title": "x"}, [{"ocid": o} for o in sample()])
    people = {r["name_raw"].lower() for r in rows("select name_raw from name where kind = 'person' and length(name_raw) > 8")}
    assert len(c["tenders"]) > 15
    winners = next(r for r in c["parts"][0]["rows"] if r["label"] == "Winner")["cells"]
    assert not {w["text"].lower() for w in winners} & people
