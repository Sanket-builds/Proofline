"""Saved cases: tenders, evidence, notes and a status. This is the only part of the API that writes.

Cases live in one SQLite file on this computer. There are no accounts, so anyone using this computer can read them.
Every change adds a line to a log in which each line carries the hash of the one before, so a later edit shows.
"""
import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from engine.indicators import RULES

from .brief import brief, compare, rti_drafts
from .replay import stored
from .store import one, rows

FILE = Path(os.environ.get("PROOFLINE_CASES", Path(__file__).parents[2] / "data" / "cases.sqlite"))
STATUSES = ("TO_REVIEW", "REVIEWING", "WAITING", "CLOSED")
SCHEMA = """
create table if not exists cases (id integer primary key autoincrement, title text not null, status text not null default 'TO_REVIEW', note text not null default '',
    created text not null, updated text not null);
create table if not exists items (id integer primary key autoincrement, case_id integer not null references cases on delete cascade, ocid text not null, code text not null default '',
    note text not null default '', state text, explanation text, fingerprint text, added text not null, unique (case_id, ocid, code));
create table if not exists log (id integer primary key autoincrement, case_id integer not null, at text not null, action text not null, detail text not null, prev text not null, hash text not null);
create table if not exists investigation_records (id integer primary key autoincrement,
    case_id integer not null references cases on delete cascade, kind text not null,
    payload text not null, created text not null, updated text not null);
create index if not exists investigation_case_kind on investigation_records(case_id,kind);
"""
MAX_ITEMS = 200
router = APIRouter(prefix="/api/cases", tags=["cases"])


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def db(write=False):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(FILE, timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        con.executescript(SCHEMA)
        con.execute("pragma foreign_keys = on")
        con.execute("begin immediate" if write else "begin")  # immediate: two writers can't fork the log
        yield con
        con.execute("commit")
    except BaseException:
        if con.in_transaction:
            con.execute("rollback")
        raise
    finally:
        con.close()


def seal(prev, case_id, at, action, detail):
    return hashlib.sha256(json.dumps([prev, case_id, at, action, detail], ensure_ascii=False).encode()).hexdigest()


def record(con, case_id, action, **detail):
    """Notes and titles are logged only as a hash, so deleting a case really removes what was written in it."""
    last = con.execute("select hash from log order by id desc limit 1").fetchone()
    prev, at, text = last["hash"] if last else "", now(), json.dumps(detail, sort_keys=True, ensure_ascii=False)
    con.execute("insert into log (case_id, at, action, detail, prev, hash) values (?, ?, ?, ?, ?, ?)", (case_id, at, action, text, prev, seal(prev, case_id, at, action, text)))
    con.execute("update cases set updated = ? where id = ?", (at, case_id))


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def check_log(con):
    prev = ""
    entries = con.execute("select * from log order by id").fetchall()
    for e in entries:
        if e["prev"] != prev or e["hash"] != seal(prev, e["case_id"], e["at"], e["action"], e["detail"]):
            return {"ok": False, "entries": len(entries), "broken_at": e["id"]}
        prev = e["hash"]
    return {"ok": True, "entries": len(entries), "broken_at": None}


def find(con, case_id):
    c = con.execute("select * from cases where id = ?", (case_id,)).fetchone()
    if not c:
        raise HTTPException(404, "No case with this number")
    return dict(c)


def items_of(con, case_id):
    return [dict(i) for i in con.execute("select * from items where case_id = ? order by id", (case_id,))]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NewCase(Body):
    title: str = Field(min_length=1, max_length=120)


class CaseChange(Body):
    title: str | None = Field(None, min_length=1, max_length=120)
    status: Literal["TO_REVIEW", "REVIEWING", "WAITING", "CLOSED"] | None = None
    note: str | None = Field(None, max_length=5000)


class NewItem(Body):
    ocid: str = Field(min_length=1, max_length=100)
    code: str = Field("", max_length=5)


class ItemChange(Body):
    note: str = Field(max_length=5000)


@router.get("")
def list_cases():
    with db() as con:
        return [dict(c) for c in con.execute("""select c.id, c.title, c.status, c.created, c.updated, count(distinct i.ocid) tenders, count(case when i.code <> '' then 1 end) evidence
            from cases c left join items i on i.case_id = c.id group by c.id order by c.updated desc, c.id desc""")]


@router.post("", status_code=201)
def create(body: NewCase):
    with db(write=True) as con:
        at = now()
        case_id = con.execute("insert into cases (title, created, updated) values (?, ?, ?)", (body.title, at, at)).lastrowid
        record(con, case_id, "Case created", title_sha256=digest(body.title))
        return {"id": case_id}


@router.get("/{case_id}")
def read(case_id: int):
    with db() as con:
        case, items = find(con, case_id), items_of(con, case_id)
        log = [{"at": e["at"], "action": e["action"], "detail": json.loads(e["detail"])} for e in con.execute("select * from log where case_id = ? order by id desc limit 200", (case_id,))]
        chain = check_log(con)
    tenders = []
    for ocid in dict.fromkeys(i["ocid"] for i in items):
        t = one("select t.ocid, t.tender_id, t.title, t.buyer, t.state, t.published, t.estimate, t.supplier, b.triggered, b.cannot_compute from tender t join brief b using (ocid) where ocid = ?", [ocid])
        current = {x["code"]: x for x in stored(ocid)} if t else {}
        mine = [i for i in items if i["ocid"] == ocid]
        tenders.append({
            "ocid": ocid, "tender": t, "item": next((i for i in mine if not i["code"]), None),
            "evidence": [{"id": i["id"], "code": i["code"], "note": i["note"], "added": i["added"], "saved": {"state": i["state"], "explanation": i["explanation"]},
                          "name": RULES.get(i["code"], {}).get("name", i["code"]), "changed": current.get(i["code"], {}).get("fingerprint") != i["fingerprint"],
                          "current": {k: current[i["code"]][k] for k in ("state", "reason", "explanation")} if i["code"] in current else None} for i in mine if i["code"]]})
    return {**case, "tenders": tenders, "log": log, "log_check": chain}


@router.patch("/{case_id}")
def change(case_id: int, body: CaseChange):
    with db(write=True) as con:
        case = find(con, case_id)
        for field, value in body.model_dump(exclude_none=True).items():
            if value != case[field]:
                con.execute(f"update cases set {field} = ? where id = ?", (value, case_id))  # field comes from CaseChange, never from the request text
                record(con, case_id, {"title": "Title changed", "status": "Status changed", "note": "Case note changed"}[field], **({"status": value} if field == "status" else {f"{field}_sha256": digest(value)}))
        return {"ok": True}


@router.delete("/{case_id}")
def delete(case_id: int):
    with db(write=True) as con:
        find(con, case_id)
        record(con, case_id, "Case deleted")
        from .investigations import cleanup_case_documents
        cleanup_case_documents(con, case_id)
        con.execute("delete from cases where id = ?", (case_id,))
        return {"ok": True}


@router.post("/{case_id}/items", status_code=201)
def add_item(case_id: int, body: NewItem):
    """Save a tender, or one piece of evidence with the tender. The result is copied as it stands today."""
    if not one("select 1 found from tender where ocid = ?", [body.ocid]):
        raise HTTPException(404, "No tender with this ID")
    if body.code and body.code not in RULES:
        raise HTTPException(422, "Unknown indicator")
    with db(write=True) as con:
        find(con, case_id)
        have = {(i["ocid"], i["code"]) for i in items_of(con, case_id)}
        wanted = [(body.ocid, c) for c in dict.fromkeys(("", body.code)) if (body.ocid, c) not in have]
        if len(have) + len(wanted) > MAX_ITEMS:
            raise HTTPException(409, f"A case can hold up to {MAX_ITEMS} entries. Start a new case")
        for ocid, code in wanted:
            x = stored(ocid, code)[0] if code else {}
            con.execute("insert into items (case_id, ocid, code, state, explanation, fingerprint, added) values (?, ?, ?, ?, ?, ?, ?)",
                        (case_id, ocid, code, x.get("state"), x.get("explanation"), x.get("fingerprint"), now()))
            record(con, case_id, "Evidence saved" if code else "Tender saved", ocid=ocid, **({"code": code, "fingerprint": x["fingerprint"]} if code else {}))
        return {"added": len(wanted)}


def find_item(con, case_id, item_id):
    i = con.execute("select * from items where id = ? and case_id = ?", (item_id, case_id)).fetchone()
    if not i:
        raise HTTPException(404, "This entry is not in the case")
    return i


@router.patch("/{case_id}/items/{item_id}")
def change_item(case_id: int, item_id: int, body: ItemChange):
    with db(write=True) as con:
        i = find_item(con, case_id, item_id)
        if body.note != i["note"]:
            con.execute("update items set note = ? where id = ?", (body.note, item_id))
            record(con, case_id, "Note changed", ocid=i["ocid"], **({"code": i["code"]} if i["code"] else {}), note_sha256=digest(body.note))
        return {"ok": True}


@router.delete("/{case_id}/items/{item_id}")
def remove_item(case_id: int, item_id: int):
    """Removing a tender removes its saved evidence too."""
    with db(write=True) as con:
        i = find_item(con, case_id, item_id)
        if i["code"]:
            con.execute("delete from items where id = ?", (item_id,))
        else:
            con.execute("delete from items where case_id = ? and ocid = ?", (case_id, i["ocid"]))
        record(con, case_id, "Evidence removed" if i["code"] else "Tender removed", ocid=i["ocid"], **({"code": i["code"]} if i["code"] else {}))
        return {"ok": True}


def load(case_id):
    with db() as con:
        case, items = find(con, case_id), items_of(con, case_id)
    known = {r["ocid"] for r in rows("select ocid from tender where list_contains(?, ocid)", [[i["ocid"] for i in items]])} if items else set()
    return case, [i for i in items if i["ocid"] in known]


@router.get("/{case_id}/brief")
def case_brief(case_id: int):
    return brief(*load(case_id))


@router.get("/{case_id}/compare")
def case_compare(case_id: int):
    return compare(*load(case_id))


@router.get("/{case_id}/rti")
def case_rti(case_id: int):
    return rti_drafts(*load(case_id))
