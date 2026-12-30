"""Proofline API. The tender data is read-only; only saved cases can be written. Also serves the built website."""
import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from engine.indicators import RULES
from pipeline.link import AUTO, ORG, WHY

from . import cases, network, discovery, investigations
from .brief import question_to_ask
from .replay import raw_of, replay, stored
from .store import RUN, like, one, rows

NOT_PROOF = "Risk indicators are not proof of corruption."
NO_FLAGS = "No defined risk indicators triggered"
app = FastAPI(title="Proofline API", version="1.5.1", description="Evidence-first explorer for Indian public tenders. " + NOT_PROOF)

# Cases can be changed without a login, so only this computer may ask. This stops a hostile web page from pointing its own name at us.
HOSTS = [h.strip() for h in os.environ.get("PROOFLINE_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=HOSTS)


@app.middleware('http')
async def local_writes(request: Request, call_next):
    if request.method in ('POST','PATCH','PUT','DELETE'):
        origin=request.headers.get('origin')
        expected=request.url.scheme+'://'+request.headers.get('host','')
        if (origin and origin!=expected) or request.headers.get('sec-fetch-site')=='cross-site':
            return JSONResponse({'detail':'Case changes require the local application origin'},status_code=403)
    return await call_next(request)


app.include_router(cases.router)
app.include_router(network.router)
app.include_router(discovery.router)
app.include_router(investigations.router)


@app.post('/api/scenarios/preview')
def preview_scenario(body: investigations.Scenario):
    return investigations.recalculate(body.ocid, body.code, body.changes, body.peer_changes)


@app.get('/api/scenarios/peers')
def scenario_peers(code: str, ocid: str):
    t=one('select state,method from tender where ocid=?',[ocid])
    if not t or code not in ('F2b','F3'):
        return []
    return rows('select * from peer where code=? and starts_with(key,?) order by key',[code,t['state']+' | '+str(t['method'])+' | '])


@app.post('/api/scenarios/preview')
def preview_scenario(body: investigations.Scenario):
    return investigations.recalculate(body.ocid, body.code, body.changes, body.peer_changes)


@app.get('/api/scenarios/peers')
def scenario_peers(code: str, ocid: str):
    t=one('select state,method from tender where ocid=?',[ocid])
    if not t or code not in ('F2b','F3'):
        return []
    return rows('select * from peer where code=? and starts_with(key,?) order by key',[code,t['state']+' | '+str(t['method'])+' | '])

State = Literal["TRIGGERED", "NOT_TRIGGERED", "CANNOT_COMPUTE"]
CARD = """t.ocid, t.source, t.tender_id, t.title, t.buyer_id, t.buyer, t.org, t.state, t.category, t.fy, t.estimate, t.award_value, t.published, t.opens, t.clear_days,
    t.supplier_id, t.supplier, t.pincode, t.place, t.bid_list, t.bid_field, b.triggered, b.not_triggered, b.cannot_compute, b.quality, v.tier, v.flags"""


@app.get("/api/health")
def health():
    return {"ok": True, "tenders": one("select count(*) n from tender")["n"], "processed_at": RUN["processed_at"]}


@app.get("/api/meta")
@lru_cache
def meta():
    values = lambda sql: [r["v"] for r in rows(sql)]  # noqa: E731
    return {
        "states": values("select distinct state v from tender order by 1"),
        "years": values("select distinct fy v from tender where fy is not null order by 1 desc"),
        "categories": values("select category v from tender where category is not null group by 1 having count(*) >= 20 order by count(*) desc"),
        "buyers": rows("select buyer_id id, any_value(buyer) as name, any_value(org) org, any_value(state) state, count(*) n from tender group by 1 order by name"),
        "indicators": [{"code": c, "name": r["name"]} for c, r in RULES.items()],
        "sample": RUN["sample"], "processed_at": RUN["processed_at"],
    }


@app.get("/api/overview")
@lru_cache
def overview():
    return {
        "totals": one("""select count(*) tenders, count(distinct (state, org)) buyers, min(published) first, max(published) last,
            count(*) filter (where len(coalesce(b.triggered, [])) > 0) with_indicator, count(*) filter (where b.quality = 'CONFLICT') with_conflict from tender t join brief b using (ocid)"""),
        "indicators": indicators(),
        "tiers": {r["tier"]: r["n"] for r in rows("select tier, count(*) n from review group by 1")},
        "coverage": coverage(),
        "window_by_year": rows("""select fy, median(clear_days) as days, count(*) n from tender where source = 'assam' and clear_days is not null and fy is not null
            group by 1 having count(*) >= 100 order by 1"""),
    }


CONCENTRATION = yaml.safe_load((Path(__file__).parents[2] / "config" / "concentration.yaml").read_text(encoding="utf-8"))


@app.get("/api/concentration")
@lru_cache
def concentration():
    """HHI for each buyer with enough awards. It describes the buyer and puts no flag on any tender."""
    c = CONCENTRATION
    found = rows("""with s as (select t.state, t.org, w.supplier_id, any_value(n.display) as name, count(w.counted) wins, sum(cast(w.counted as decimal(18, 2)))::double won
            from win w join tender t using (ocid) left join (select distinct supplier_id, display from name) n on n.supplier_id = w.supplier_id group by 1, 2, 3),
        b as (select state, org, sum(wins)::bigint awards, sum(won) total from s group by all)
        select state, org, any_value(b.awards) awards, any_value(b.total) total, count(*) filter (where won > 0) firms, sum(pow(100 * won / b.total, 2)) hhi,
            list({'id': supplier_id, 'name': name, 'wins': wins, 'share': won / b.total} order by won desc, supplier_id)[1:5] top
        from s join b using (state, org) where b.awards >= ? and b.total > 0 and won is not null group by state, org order by hhi desc, org""", [c["min_awards"]])
    for b in found:
        b["band"] = "HIGH" if b["hhi"] > c["high"] else "MODERATE" if b["hhi"] >= c["moderate"] else "LOW"
    small = one("select count(*) n from (select t.state, t.org from win w join tender t using (ocid) group by all having count(w.counted) < ?)", [c["min_awards"]])["n"]
    return {"rule": c, "buyers": found, "too_few": small}


def coverage():
    return rows("""unpivot (select state, count(*) tenders, count(published) "Published date", count(opens) "Bid opening date", count(estimate) "Estimated value",
        count(coalesce(bid_list, bid_field)) "Bidder count", count(award_value) "Award value", count(supplier) "Winner" from tender group by state)
        on columns(* exclude (state, tenders)) into name field value present order by state desc, field""")


@app.get("/api/indicators")
@lru_cache
def indicators():
    counts = {(r["code"], r["state"]): r["n"] for r in rows("select code, state, count(*) n from state_of group by all")}
    reasons = rows("select code, reason, count(*) n from state_of where reason is not null group by all order by n desc")
    return [{"code": c, **{k: v for k, v in r.items() if k != "applies_to"}, "counts": {s: counts.get((c, s), 0) for s in ("TRIGGERED", "NOT_TRIGGERED", "CANNOT_COMPUTE")},
             "reasons": [x for x in reasons if x["code"] == c]} for c, r in RULES.items()]


@app.get("/api/tenders")
def tenders(q: str = Query("", max_length=200), state: str = Query("", max_length=40), fy: str = Query("", max_length=12), category: str = Query("", max_length=120),
            buyer: str = Query("", max_length=12), org: str = Query("", max_length=200), supplier: str = Query("", max_length=120), supplier_id: str = Query("", max_length=12), pincode: str = Query("", pattern=r"^\d{0,6}$"),
            min_value: float | None = Query(None, ge=0), max_value: float | None = Query(None, ge=0), bidders: int | None = Query(None, ge=1, le=1000),
            indicator: str = "", indicator_state: State = "TRIGGERED", any_indicator: bool = False, tier: Literal["", "A", "B", "NONE", "UNKNOWN"] = "", quality: Literal["", "CLEAR", "CONFLICT", "INVALID"] = "",
            sort: Literal["review", "newest", "oldest", "value", "window", "gap"] = "review", page: int = Query(1, ge=1, le=10000), size: int = Query(25, ge=1, le=100)):
    where, args = ["true"], []
    for word in q.split():
        # People can be found only by their code: `supplier` never holds a person's name.
        where.append("concat_ws(' ', t.title, t.tender_id, t.ocid, t.buyer, t.supplier, t.category, t.place) ilike ? escape '\\'")
        args.append(like(word))
    if supplier:
        where.append("exists (select 1 from win w join name n using(supplier_id) where w.ocid=t.ocid and n.kind='firm' and n.display ilike ? escape '\\')")
        args.append(like(supplier))
    if pincode:
        where.append("starts_with(t.pincode, ?)")
        args.append(pincode)
    for test, v in (("t.state = ?", state), ("t.fy = ?", fy), ("t.category = ?", category), ("t.buyer_id = ?", buyer), ("t.org = ?", org), ("t.ocid in (select ocid from win where supplier_id = ?)", supplier_id), ("v.tier = ?", tier),
                    ("t.estimate >= ?", min_value), ("t.estimate <= ?", max_value), ("t.ocid in (select ocid from indicator where code='F1' and reason is null and value = ?)", bidders)):
        if v not in ("", None):
            where.append(test)
            args.append(v)
    if quality:
        if quality == 'CLEAR':
            where.append("not exists(select 1 from ledger l where l.ocid=t.ocid and l.status in ('CONFLICT','INVALID'))")
        else:
            where.append("exists(select 1 from ledger l where l.ocid=t.ocid and l.status=?)")
            args.append(quality)
    if any_indicator:
        where.append("len(coalesce(b.triggered, [])) > 0")
    if indicator:
        if indicator not in RULES:
            raise HTTPException(422, "Unknown indicator")
        where.append("t.ocid in (select ocid from state_of where code = ? and state = ?)")
        args += [indicator, indicator_state]
    order = {"review": "v.tier, v.flags desc, v.rare desc, t.estimate desc nulls last", "newest": "t.published desc nulls last", "oldest": "t.published nulls last", "value": "t.estimate desc nulls last", "window": "t.clear_days nulls last", "gap": "t.price_ratio desc nulls last"}[sort]
    base = f"from tender t join brief b using (ocid) join review v using (ocid) where {' and '.join(where)}"
    found = rows(f"select {CARD}, count(*) over () total {base} order by {order}, t.ocid limit {size} offset {(page - 1) * size}", args)
    total = found[0]["total"] if found else (one(f"select count(*) n {base}", args)["n"] if page > 1 else 0)
    return {"total": total, "page": page, "size": size, "items": [{k: v for k, v in r.items() if k != "total"} for r in found]}


def get_tender(ocid):
    t = one(f"select {CARD}, t.description, t.office, t.contract_type, t.contract_days, t.contract_start, t.method, t.method_raw, t.closes, t.awards from tender t join brief b using (ocid) join review v using (ocid) where t.ocid = ?", [ocid])
    if not t:
        raise HTTPException(404, "No tender with this ID")
    return t


def summary(t, found):
    """Plain sentences built only from fields in the record."""
    day = lambda d: f"{d.day} {d:%B %Y}"  # noqa: E731
    out = [f"{t['buyer']} asked for bids on this work."]
    if t["published"] and t["clear_days"] is not None:
        out.append(f"The tender was published on {day(t['published'])} and bids were opened on {day(t['opens'])}, leaving {t['clear_days']} clear day{'' if t['clear_days'] == 1 else 's'} to bid.")
    elif t["published"]:
        out.append(f"The tender was published on {day(t['published'])}. The bidding time can't be worked out from the dates given.")
    bids = next(x for x in found if x["code"] == "F1")
    if bids["value"] is not None:
        out.append(f"{int(bids['value'])} bid{' was' if bids['value'] == 1 else 's were'} recorded.")
    elif bids["reason"] == "CONFLICT":
        out.append("The source gives conflicting bidder counts.")
    if t["supplier"]:
        out.append(f"The recorded winner is {t['supplier']}." if t["awards"] == 1 else f"{t['awards']} awards are recorded. The largest went to {t['supplier']}.")
    else:
        out.append("The source does not record a winner.")
    gap = next(x for x in found if x["code"] == "F3")["value"]
    if gap is not None:
        out.append("The award equals the estimate." if abs(gap - 1) < 0.0005 else f"The award is {gap:.1f} times the estimate." if gap >= 2 else f"The award is {abs(gap - 1):.1%} {'above' if gap > 1 else 'below'} the estimate.")
    return " ".join(out)


@app.get("/api/suppliers")
def suppliers(q: str = Query("", max_length=120), state: Literal["", "assam", "hp"] = "", won: bool = False, spelled: bool = False,
              sort: Literal["wins", "value", "bids", "name"] = "wins", page: int = Query(1, ge=1, le=10000), size: int = Query(25, ge=1, le=100)):
    """Firms only. Individual contractors are never listed here."""
    where, args = ["true"], []
    for word in q.split()[:8]:
        where.append("supplier_id in (select supplier_id from name where kind = 'firm' and name_raw ilike ? escape '\\')")
        args.append(like(word))
    if state:
        where.append("list_contains(sources, ?)")
        args.append(state)
    where += ["wins > 0"] * won + ["spellings > 1"] * spelled
    test = " and ".join(where)
    order = {"wins": "wins desc, value desc nulls last", "value": "value desc nulls last", "bids": "bids desc, wins desc", "name": "lower(name)"}[sort]
    return {"total": one(f"select count(*) n from supplier where {test}", args)["n"], "page": page, "size": size,
            "items": rows(f"select * from supplier where {test} order by {order}, supplier_id limit {size} offset {(page - 1) * size}", args)}


@app.get("/api/suppliers/{supplier_id}")
def supplier(supplier_id: str):
    s = one("select * from supplier where supplier_id = ?", [supplier_id])
    if not s:
        raise HTTPException(404, "No firm with this ID. Individual contractors do not have a page")
    near = rows("""select o.supplier_id id, o.name, min(l.rule) as rule from link l join supplier o on o.supplier_id = case when l.id_a = $1 then l.id_b else l.id_a end
        where not l.merged and (l.id_a = $1 or l.id_b = $1) and o.supplier_id <> $1 group by 1, 2 order by 2""", [supplier_id])
    return {
        "supplier": s,
        "spellings": sorted(rows("""select n.name_raw as name, n.source,
            (select count(distinct ocid) from award a join tender t using (ocid) where a.name_raw = n.name_raw and t.source = n.source) wins,
            (select count(distinct ocid) from bid b join tender t using (ocid) where b.name_raw = n.name_raw and t.source = n.source) bids
            from name n where supplier_id = ?""", [supplier_id]), key=lambda x: (-x["wins"] - x["bids"], x["name"])),
        "links": [{**x, "why": WHY[x["rule"]]} for x in rows("select name_a, name_b, rule from link where id_a = ? and merged and rule <> 'SPACING' order by 1, 2", [supplier_id])],
        "similar": [{**x, "why": WHY[x["rule"]]} for x in near],
        "buyers": rows("""select t.state, t.org, count(*) wins, sum(w.counted) as value, count(*) - count(w.counted) uncounted, min(t.published) first, max(t.published) last
            from win w join tender t using (ocid) where w.supplier_id = ? group by 1, 2 order by wins desc, value desc nulls last, 2""", [supplier_id]),
        "wins": rows("""select t.ocid, t.title, t.org, t.published, t.estimate, w.value, w.counted is not null counted from win w join tender t using (ocid)
            where w.supplier_id = ? order by t.published desc nulls last, t.ocid limit 100""", [supplier_id]),
    }


def winner(supplier_id):
    """The spellings grouped under this winner. For an individual, only the caution is given."""
    found = rows("select name_raw, kind, caution from name where supplier_id = ? order by 1", [supplier_id]) if supplier_id else []
    if not found:
        return None
    firm = found[0]["kind"] == "firm"
    links = rows("select name_a, name_b, rule from link where id_a = ? and merged and rule <> 'SPACING' order by 1, 2", [supplier_id]) if firm else []
    return {"id": supplier_id, "kind": found[0]["kind"], "caution": found[0]["caution"], "names": sorted({x["name_raw"] for x in found}) if firm else [], "links": [{**x, "why": WHY[x["rule"]]} for x in links]}


@app.get("/api/tenders/{ocid}")
def tender(ocid: str):
    t, found = get_tender(ocid), stored(ocid)
    source = next(s for s in RUN["sources"] if s["key"] == t["source"])
    timeline = [{"stage": a, "label": b, "at": t[c]} for a, b, c in (("Tender", "Published", "published"), ("Tender", "Bidding closes", "closes"), ("Tender", "Bids opened", "opens"))]
    change = one("select amendment, amended from tender where ocid = ?", [ocid])
    if change["amended"]:
        timeline.append({"stage": "Tender", "label": f"Change recorded: {change['amendment'] or 'not stated what'}", "at": change["amended"]})
    timeline.append({"stage": "Award", "label": "Contract start given in the award", "at": t["contract_start"]})
    return {
        "tender": t, "summary": summary(t, found), "timeline": timeline, "indicators": [{**x, "ask": question_to_ask(x)} for x in found], "source": source,
        "date_problems": discovery.date_problems(t),
        "headline": NOT_PROOF if t["triggered"] else NO_FLAGS,
        "bids": rows("select n.display bidder, b.status, b.submitted from bid b left join name n on n.name_raw = b.name_raw and n.source = ? where b.ocid = ? order by b.submitted nulls last, n.display", [t["source"], ocid]),
        "earlier": rows("select t.ocid, t.tender_id, t.published, t.estimate, r.days from reissue r join tender t using (ocid) where r.next_ocid = ?", [ocid]),
        "later": rows("select t.ocid, t.tender_id, t.published, t.estimate, r.days from reissue r join tender t on t.ocid = r.next_ocid where r.ocid = ?", [ocid]),
        "winner": winner(t["supplier_id"]), "buyer_link": one("select org, org_rule as rule from buyer where buyer_id = ?", [t["buyer_id"]]) | {"why": ORG},
        "ledger": rows("select field, original, normalized, transformation, status, reason from ledger where ocid = ? order by array_position(['CONFLICT','INVALID','INFERRED','FLAGGED','REPAIRED'], status), field", [ocid]),
        "cppp": rows("select award_id, portal, title, buyer, award_date, bids from cppp where ocid = ? order by award_date", [ocid]),
    }


@app.get("/api/tenders/{ocid}/indicators/{code}/replay")
def replay_indicator(ocid: str, code: str):
    get_tender(ocid)
    if code not in RULES:
        raise HTTPException(404, "Unknown indicator")
    return replay(ocid, code)


PRIVATE = re.compile(r"contactpoint|telephone|phone|email|fax", re.I)


def redact(o, names, key=""):
    if PRIVATE.search(key):
        return "[withheld: contact detail]"
    if isinstance(o, dict):
        return {k: redact(v, names, k) for k, v in o.items()}
    if isinstance(o, list):
        return [redact(v, names, key) for v in o]
    return names.get(o, o) if isinstance(o, str) else o


@app.get("/api/tenders/{ocid}/raw")
def raw(ocid: str):
    """The source record. Only people's names and contact details are replaced, and the reply says how many."""
    get_tender(ocid)
    rec, names = raw_of(ocid), {}
    for r in rows("""select n.name_raw, n.display from name n where n.kind = 'person' and n.source = ? and n.name_raw in
                     (select name_raw from bid where ocid = ? union select name_raw from award where ocid = ?)""", [rec["source"], ocid, ocid]):
        names[r["name_raw"]] = names[re.sub(r"[^a-z0-9]", "", r["name_raw"].lower())] = r["display"]  # source party IDs are built from the name
    source = next(s for s in RUN["sources"] if s["key"] == rec["source"])
    return {"record": redact(json.loads(rec["raw"]), names), "people_coded": len({*names.values()}), "sha256": rec["sha256"], "position": rec["position"] + 1, "source": source}


@app.get("/api/quality")
@lru_cache
def quality():
    return {
        "statuses": rows("select status, count(*) n, count(distinct ocid) tenders from ledger group by 1 order by n desc"),
        "kinds": rows("select transformation, status, count(*) n, count(distinct ocid) tenders, arg_min(original, ocid) original, arg_min(normalized, ocid) normalized, arg_min(reason, ocid) reason from ledger group by 1, 2 order by n desc"),
        "coverage": coverage(), "sources": RUN["sources"], "date_orders": RUN["assam_date_orders"],
        "bid_counts": one("""with c as (select ocid, min(bids) cppp from cppp where bids is not null group by 1 having count(distinct bids) = 1)
            select count(*) filter (where bid_list is not null and bid_field is not null) both_present, count(*) filter (where bid_list <> bid_field) disagree,
            count(*) filter (where bid_list <> bid_field and cppp is not null) checked, count(*) filter (where bid_list <> bid_field and cppp = bid_list) list_right,
            count(*) filter (where bid_list <> bid_field and cppp = bid_field) field_right, count(cppp) linked from tender left join c using (ocid)"""),
        "run": {k: RUN[k] for k in ("processed_at", "normaliser_version", "rules_sha256")},
    }


@app.get("/api/quality/ledger")
def ledger(status: str = Query("", max_length=20), field: str = Query("", max_length=100), change: str = Query("", max_length=60), ocid: str = Query("", max_length=100),
           page: int = Query(1, ge=1, le=20000), size: int = Query(25, ge=1, le=100)):
    where, args = ["true"], []
    for col, v in (("status", status), ("field", field), ("transformation", change), ("ocid", ocid)):
        if v:
            where.append(f"{col} = ?")
            args.append(v)
    test = " and ".join(where)
    return {"total": one(f"select count(*) n from ledger where {test}", args)["n"], "page": page, "size": size,
            "items": rows(f"select * from ledger where {test} order by ocid, field, transformation limit {size} offset {(page - 1) * size}", args)}


ACCURACY = Path(__file__).parents[2] / "labels" / "accuracy.json"


@app.get("/api/links")
def links(rule: str = Query("", max_length=20), merged: bool | None = None, q: str = Query("", max_length=120), page: int = Query(1, ge=1, le=10000), size: int = Query(25, ge=1, le=100)):
    """Every firm-name link and the rule behind it. People are never linked by similarity, so none appear here."""
    where, args = ["true"], []
    for test, v in (("rule = ?", rule), ("merged = ?", merged), ("concat_ws(' ', name_a, name_b) ilike ? escape '\\'", like(q.strip()) if q.strip() else "")):
        if v not in ("", None):
            where.append(test)
            args.append(v)
    test = " and ".join(where)
    return {
        "total": one(f"select count(*) n from link where {test}", args)["n"], "page": page, "size": size,
        "items": rows(f"select name_a, source_a, name_b, source_b, rule, merged from link where {test} order by rule = 'SPACING', name_a, name_b limit {size} offset {(page - 1) * size}", args),
        "rules": [{"rule": k, "why": v, "auto": k in AUTO, "n": n} for k, v in WHY.items() if (n := one("select count(*) n from link where rule = ?", [k])["n"])],
        "firms": one("select count(distinct name_raw) as names, count(distinct supplier_id) as suppliers from name where kind = 'firm'"),
        "buyers": one("select count(*) as names, count(distinct (state, org)) as organisations from buyer"),
        "buyer_links": rows("select state, buyer_raw as name, org, org_rule as rule from buyer where org_rule in ('FUNDING', 'WORD_ORDER') order by 1, 2"),
        "people_repeated": one("select count(distinct supplier_id) n from name where kind = 'person' and caution = 'REPEATED'")["n"],
        "accuracy": json.loads(ACCURACY.read_text(encoding="utf-8")) if ACCURACY.exists() else None,
    }


SITE = Path(__file__).parents[2] / "frontend" / "dist"


@app.get('/api/demo/{filename}')
def demo_document(filename: str):
    if filename not in ('synthetic-office-2.csv','synthetic-office-16.csv','synthetic-rti-response.txt'):
        raise HTTPException(404,'No such demonstration document')
    return FileResponse(Path(__file__).parents[2]/'docs'/'demo'/filename,filename=filename)


if SITE.exists():
    app.mount("/assets", StaticFiles(directory=SITE / "assets"))

    @app.get("/{path:path}", include_in_schema=False)
    def site(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "No such endpoint")
        file = (SITE / path).resolve()
        return FileResponse(file if path and file.is_file() and file.is_relative_to(SITE.resolve()) else SITE / "index.html")
