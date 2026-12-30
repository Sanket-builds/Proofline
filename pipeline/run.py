"""Build data/processed/*.parquet from data/raw.   Usage: python -m pipeline.run [--sample N]

Raw files are never changed. Each stage writes Parquet, and DuckDB reads the Parquet for the analysis.
"""
import argparse
import gzip
import hashlib
import json
import os
import shutil
import sys
import time
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import ijson
import openpyxl
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from engine.indicators import CANCELLED, CONFIG_SHA, EITHER, PEER_STATS, RETENDERED, STAGES, evaluate, fingerprint, peer_key, share_sql, win_sql

from . import normalize as nz
from .link import SHORT, key, link, link_buyers
from .link import VERSION as LINK_VERSION
from .names import is_firm, norm

ROOT = Path(__file__).parent.parent
RAW = Path(os.environ.get("PROOFLINE_RAW", ROOT / "data" / "raw"))
OUT = Path(os.environ.get("PROOFLINE_DATA", ROOT / "data" / "processed"))
SOURCES = yaml.safe_load((ROOT / "config" / "sources.yaml").read_text(encoding="utf-8"))

S, F, I, T, B = pa.string(), pa.float64(), pa.int64(), pa.timestamp("us"), pa.bool_()
SCHEMAS = {
    "tender_base": dict(ocid=S, source=S, tender_id=S, title=S, description=S, buyer_raw=S, office=S, category=S, contract_type=S, fy=S, place=S, pincode=S,
                        contract_start=T, contract_days=I, amendment=S, amended=T, method=S, method_raw=S, estimate=F, published=T, closes=T, opens=T, clear_days=I,
                        bid_list=I, bid_field=I, award_value=F, award_count=I, price_ratio=F, state=S, peer_group=S),
    "bid": dict(ocid=S, name_raw=S, status=S, submitted=T),
    "award": dict(ocid=S, name_raw=S, value=F),
    "ledger_base": dict(ocid=S, source=S, field=S, original=S, normalized=S, transformation=S, status=S, reason=S, version=S, processed_at=T),
    "raw_record": dict(ocid=S, source=S, position=I, sha256=S, raw=S),
    "indicator": dict(ocid=S, code=S, version=S, state=S, reason=S, value=F, threshold=F, calculation=S, explanation=S, inputs=S, peer=S, problems=S, fingerprint=S),
}


class Writer:
    """Streams rows to Parquet in batches, so the 382 MB Assam file never sits in memory."""

    def __init__(self, folder, *names):
        self.schemas = {n: pa.schema(list(SCHEMAS[n].items())) for n in names}
        self.files = {n: pq.ParquetWriter(folder / f"{n}.parquet", s, compression="zstd") for n, s in self.schemas.items()}
        self.rows = {n: [] for n in names}

    def add(self, name, rows, limit=4000):
        self.rows[name] += rows
        if len(self.rows[name]) >= limit:
            self.flush(name)

    def flush(self, name):
        if self.rows[name]:
            self.files[name].write_table(pa.Table.from_pylist(self.rows[name], schema=self.schemas[name]))
            self.rows[name].clear()

    def close(self):
        for name, f in self.files.items():
            self.flush(name)
            f.close()


def canonical(raw):
    return json.dumps(raw, ensure_ascii=False, sort_keys=True, default=str)


def read_assam():
    with zipfile.ZipFile(RAW / SOURCES["assam"]["file"]) as z, z.open("package.json") as f:
        yield from ijson.items(f, "releases.item", use_float=True)


def sheet(book, name):
    rows = book[name].iter_rows(values_only=True)
    head = next(rows)
    for row in rows:
        record = {str(k).strip(): v for k, v in zip(head, row) if k and v is not None}
        if record.get("ocid"):
            yield record


def read_hp():
    book = openpyxl.load_workbook(RAW / SOURCES["hp"]["file"], read_only=True)
    awards = defaultdict(list)
    for a in sheet(book, "awards"):
        awards[a["ocid"]].append(a)
    for t in sheet(book, "tenders"):
        yield {"tender": t, "awards": awards.get(t["ocid"], [])}


READERS = {"assam": read_assam, "hp": read_hp}


def group_of(row):
    return peer_key(row["state"], row["method"], row["estimate"], row["fy"])


def ingest(folder, stamp, sample):
    out, orders, seen = Writer(folder, "tender_base", "bid", "award", "ledger_base", "raw_record"), Counter(), set()
    for source, read in READERS.items():
        for position, item in enumerate(read()):
            if sample and position >= sample:
                break
            text = canonical(item)
            rec = nz.normalize(source, json.loads(text))  # from the stored text, exactly as a replay will do it
            if rec.ocid in seen:
                sys.exit(f"Duplicate record ID {rec.ocid} in {source}. Decide how to handle it before continuing.")
            seen.add(rec.ocid)
            orders.update(rec.date_orders)
            out.add("raw_record", [{"ocid": rec.ocid, "source": source, "position": position, "sha256": hashlib.sha256(text.encode()).hexdigest(), "raw": text}], 1000)
            out.add("tender_base", [{**rec.row, "peer_group": group_of(rec.row)}])
            out.add("bid", rec.bids)
            out.add("award", rec.awards)
            out.add("ledger_base", [{**e, "processed_at": stamp} for e in rec.ledger])
    out.close()
    if orders["opposite"]:
        sys.exit(f"{orders['opposite']} Assam dates only make sense as YYYY-MM-DD, so the day-first reading is not safe. Stopping.")
    return dict(orders)


def load_ocp131(con, folder, stamp):
    """OCP 131 covers the same Assam tenders. Only its stage is used. It adds nothing else our main file lacks."""
    ours = dict(con.execute(f"select tender_id, ocid from '{(folder / 'tender_base.parquet').as_posix()}' where source = 'assam'").fetchall())
    kinds = dict(con.execute(f"select ocid, amendment from '{(folder / 'tender_base.parquet').as_posix()}' where amendment is not null").fetchall())
    rows, notes, total = [], [], 0
    with gzip.open(RAW / SOURCES["ocp131"]["file"], "rt", encoding="utf-8") as f:
        for line in f:
            t = json.loads(line)["tender"]
            total += 1
            ocid, stage = ours.get(t["id"]), t.get("stage")
            if ocid and stage and stage != "NA":
                rows.append({"ocid": ocid, "stage": stage})
                if stage in STAGES and ocid not in kinds:
                    notes.append({"ocid": ocid, "source": "ocp131", "field": "ocp131.jsonl.gz: tender.stage", "original": stage, "normalized": None, "transformation": "Compare with OCP 131",
                                  "status": "FLAGGED", "reason": "OCP 131 says this, but the Assam file has no matching record. Both are shown", "version": nz.VERSION, "processed_at": stamp})
    pq.write_table(pa.Table.from_pylist(rows, schema=pa.schema([("ocid", S), ("stage", S)])), folder / "ocp131.parquet")
    pq.write_table(pa.Table.from_pylist(notes, schema=pa.schema(list(SCHEMAS["ledger_base"].items()))), folder / "ledger_ocp.parquet")
    print(f"  {total:,} records, {len(rows):,} matched with a stage")
    return {r["ocid"]: r["stage"] for r in rows}


def trace_reissues(con, folder):
    """Find the tender that replaced a cancelled one: same buyer, same title, published within a year from the day of the change.
    Kept only when one cancelled tender points to it and no other, so repeated titles never create a false chain."""
    titles, cut = defaultdict(list), []
    for ocid, org, title, pub, kind, on in con.execute(f"select ocid, org, title, published, amendment, amended from '{(folder / 'tender.parquet').as_posix()}' where source = 'assam' order by published, ocid").fetchall():
        name = "".join(c for c in (title or "").lower() if c.isalnum())
        if len(name) >= 15 and pub:
            titles[org, name].append((pub, ocid))
            if on and kind in (CANCELLED, RETENDERED, EITHER):
                cut.append((ocid, on, (org, name)))
    claims = defaultdict(list)
    for ocid, on, where in cut:
        later = [(pub, o) for pub, o in titles[where] if o != ocid and on.date() <= pub.date() <= on.date() + timedelta(days=365)]
        if later:
            claims[later[0][1]].append((ocid, (later[0][0].date() - on.date()).days))
    rows = [{"ocid": c[0][0], "next_ocid": o, "days": c[0][1]} for o, c in claims.items() if len(c) == 1]
    pq.write_table(pa.Table.from_pylist(rows, schema=pa.schema([("ocid", S), ("next_ocid", S), ("days", I)])), folder / "reissue.parquet")


def cross_check_cppp(con, folder, stamp):
    """Keep only CPPP award records that share an exact tender ID and state with ours."""
    path = (RAW / SOURCES["cppp"]["file"]).as_posix()
    con.execute(f"""copy (
        select t.ocid, a.award_id, any_value(a.portal) portal, any_value(a.title) title, any_value(a.buyer_org) buyer, any_value(try_cast(a.award_date as date)) award_date,
               any_value(nullif(try_cast(a.n_bids as bigint), 0)) bids, any_value(try_cast(a.value_as_recorded as double)) as value_recorded
        from read_csv('{path}', all_varchar=true, header=true) a
        join '{(folder / "tender_base.parquet").as_posix()}' t on t.tender_id = trim(a.tender_id) and lower(t.state) = lower(a.portal_state)
        group by 1, 2 order by 1, 2) to '{(folder / "cppp.parquet").as_posix()}' (format parquet)""")
    # A tender with several CPPP awards is used only when they all give the same count.
    agreed = f"""select ocid, min(bids) n from '{(folder / "cppp.parquet").as_posix()}' where bids is not null group by 1 having count(distinct bids) = 1"""
    # Our own counts agree but CPPP differs: a conflict that ingest could not see.
    con.execute(f"""copy (select * from '{(folder / "ledger_base.parquet").as_posix()}' union all select * from '{(folder / "ledger_ocp.parquet").as_posix()}' union all
        select t.ocid, t.source, 'cppp_awards_resolved.csv: n_bids', format('source says {{}}, CPPP says {{}}', coalesce(t.bid_list, t.bid_field), c.n), null, 'Compare with CPPP', 'CONFLICT',
               'Both are kept. Neither is chosen', '{nz.VERSION}', timestamp '{stamp}'
        from '{(folder / "tender_base.parquet").as_posix()}' t join ({agreed}) c using (ocid)
        where coalesce(t.bid_list, t.bid_field) <> c.n and coalesce(t.bid_field, t.bid_list) = coalesce(t.bid_list, t.bid_field))
        to '{(folder / "ledger.parquet").as_posix()}' (format parquet, compression zstd)""")
    return dict(con.execute(agreed).fetchall())


def name_table(con, folder):
    """Group the spellings of each bidder and winner. People get a code here, before anything is shown.

    A name is taken together with its state. Only registered company forms are matched across states.
    """
    at = lambda n: (folder / f"{n}.parquet").as_posix()  # noqa: E731
    buyers = [{"state": s, "buyer_raw": b, "buyer_id": f"B{i}", "org": o, "org_rule": r} for i, (s, b, o, r) in enumerate(link_buyers(con.execute(
        f"select distinct state, buyer_raw from '{at('tender_base')}' order by all").fetchall()), 1)]
    org = {(b["state"], b["buyer_raw"]): b["org"] for b in buyers}
    used, orgs, times, twice = defaultdict(set), defaultdict(set), Counter(), Counter()
    for name, source, ocid, table, state, buyer in con.execute(f"""select x.name_raw, t.source, x.ocid, x.tab, t.state, t.buyer_raw from (select ocid, name_raw, 'bid' tab from '{at("bid")}'
            union all select ocid, name_raw, 'award' from '{at("award")}') x join '{at("tender_base")}' t using (ocid) where x.name_raw is not null""").fetchall():
        used[name, source].add(ocid)
        orgs[name, source].add(org[state, buyer])
        times[name, source] += 1
        if table == "bid":
            twice[name, source, ocid] += 1
    seen = sorted(used)
    firms, groups = [x for x in seen if is_firm(x[0])], defaultdict(list)
    top, links = link([n for n, _ in firms], [used[x] for x in firms], [s for _, s in firms], [orgs[x] for x in firms])
    for x, t in zip(firms, top):
        groups["firm", *firms[t]].append(x)
    for name, source in seen:
        if not is_firm(name):
            groups["person", norm(name), source].append((name, source))
    # Ordered by hash, so a contractor's number gives no hint of the name.
    order, rows, ids = sorted(groups.items(), key=lambda g: hashlib.sha256(repr(g[0]).encode()).hexdigest()), [], {}
    for i, ((kind, *_), members) in enumerate(order, 1):
        best = min((n for n, _ in members), key=lambda n: (-sum(times[n, s] for m, s in members if m == n), n))
        bids = Counter()
        for (name, source) in members:
            for ocid in used[name, source]:
                bids[ocid] += twice[name, source, ocid]
        k = key(best)
        caution = ("REPEATED" if max(bids.values()) > 1 else "SHORT_NAME" if kind == "firm" and not k.company and len(k.core) < SHORT else None)
        for name, source in members:
            ids[name, source] = f"S{i}"
            rows.append({"name_raw": name, "source": source, "supplier_id": f"S{i}", "kind": kind, "caution": caution,
                         "display": " ".join(best.split()) if kind == "firm" else f"Contractor C-{i}"})
    text = lambda *names: pa.schema([(n, S) for n in names])  # noqa: E731
    pq.write_table(pa.Table.from_pylist(rows, schema=text("name_raw", "source", "supplier_id", "kind", "caution", "display")), folder / "name.parquet")
    # The trace of every link. Firms only: people are never linked by similarity.
    pq.write_table(pa.Table.from_pylist([{"name_a": firms[x["a"]][0], "source_a": firms[x["a"]][1], "id_a": ids[firms[x["a"]]], "name_b": firms[x["b"]][0], "source_b": firms[x["b"]][1],
                                          "id_b": ids[firms[x["b"]]], "rule": x["rule"], "merged": x["merged"], "version": LINK_VERSION} for x in links],
                                        schema=text("name_a", "source_a", "id_a", "name_b", "source_b", "id_b", "rule").append(pa.field("merged", B)).append(pa.field("version", S))), folder / "link.parquet")
    pq.write_table(pa.Table.from_pylist(buyers, schema=text("state", "buyer_raw", "buyer_id", "org", "org_rule")), folder / "buyer.parquet")
    con.execute(f"""copy (
        with won as (select a.ocid, n.supplier_id, n.display supplier, n.kind supplier_kind, row_number() over (partition by a.ocid order by a.value desc nulls last, n.supplier_id) r,
                            count(*) over (partition by a.ocid) awards from '{at("award")}' a join '{at("tender_base")}' t using (ocid) join '{at("name")}' n on n.name_raw = a.name_raw and n.source = t.source)
        select t.*, b.buyer_id, b.buyer_raw buyer, b.org, w.supplier_id, w.supplier, w.supplier_kind, coalesce(w.awards, 0) awards from '{at("tender_base")}' t
        join '{at("buyer")}' b using (state, buyer_raw)
        left join won w on w.ocid = t.ocid and w.r = 1 order by t.published, t.ocid) to '{at("tender")}' (format parquet, compression zstd)""")


def build_peers(con, folder):
    """Figures for each comparison group and indicator, by linear interpolation. Returns {group: {code: figures}}."""
    parts = [f"select '{code}' code, peer_group as key, count(*) n, {figures} from '{(folder / 'tender.parquet').as_posix()}' where {column} is not null and peer_group is not null group by all"
             for code, (column, figures) in PEER_STATS.items()]
    con.execute(f"copy ({' union all by name '.join(parts)} order by code, key) to '{(folder / 'peer.parquet').as_posix()}' (format parquet)")
    out = defaultdict(dict)
    for row in pq.read_table(folder / "peer.parquet").to_pylist():
        code = row.pop("code")
        out[row["key"]][code] = {k: v for k, v in row.items() if v is not None}
    return out


def buyer_shares(con, folder):
    """{ocid: figures for F4}: the winner's part of what this buyer awarded in the year."""
    at = {n: f"'{(folder / f'{n}.parquet').as_posix()}'" for n in ("award", "tender", "name")}
    con.execute(f"create temp table win as {win_sql(at['award'], at['tender'], at['name'])}")
    found = con.execute(share_sql("win", at["tender"])).to_arrow_table().to_pylist()
    return {r.pop("ocid"): r for r in found}


def run_indicators(folder, cppp, stages, peers, shares):
    out, counts = Writer(folder, "indicator"), Counter()
    for batch in pq.ParquetFile(folder / "raw_record.parquet").iter_batches(500, columns=["ocid", "source", "raw"]):
        for r in batch.to_pylist():
            rec = nz.normalize(r["source"], json.loads(r["raw"]))
            facts = nz.add_outside(rec.facts, cppp.get(rec.ocid), stages.get(rec.ocid))
            key = group_of(rec.row)
            groups = {code: peers[key].get(code, {"key": key, "n": 0}) for code in PEER_STATS} if key else {}
            for x in evaluate(facts, {**groups, "F4": shares.get(rec.ocid)}):
                counts[(x["code"], x["state"])] += 1
                out.add("indicator", [{**x, "ocid": rec.ocid, "fingerprint": fingerprint(x),
                                       **{k: json.dumps(x[k], ensure_ascii=False, default=str) for k in ("inputs", "peer", "problems")}}], 6000)
    out.close()
    return counts


def file_info(key):
    s, path = SOURCES[key], RAW / SOURCES[key]["file"]
    with open(path, "rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if s.get("sha256") and s["sha256"] != digest:
        print(f"Note: {s['file']} differs from the version this project was checked against.")
    return {"key": key, **s, "bytes": path.stat().st_size, "sha256": digest}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sample", type=int, default=0, help="only read the first N records of each source")
    sample = p.parse_args().sample
    gone = [str(RAW / s["file"]) for s in SOURCES.values() if not (RAW / s["file"]).exists()]
    if gone:
        sys.exit("Missing source files:\n  " + "\n  ".join(gone) + "\nRun: python scripts/fetch_data.py")
    folder, stamp = OUT.with_name(OUT.name + "_new"), datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    shutil.rmtree(folder, ignore_errors=True)  # our own half-built output
    folder.mkdir(parents=True)
    con = duckdb.connect()
    con.execute("set memory_limit='500MB'; set threads=2; set preserve_insertion_order=false")
    con.execute(f"set temp_directory='{(folder / 'tmp').as_posix()}'")

    def step(name, fn, *args):
        start = time.time()
        got = fn(*args)
        print(f"{name}: {time.time() - start:.1f}s", flush=True)
        return got

    sources = step("Fingerprint sources", lambda: [file_info(k) for k in SOURCES])
    orders = step("Ingest and normalise", ingest, folder, stamp, sample)
    stages = step("OCP 131", load_ocp131, con, folder, stamp)
    cppp = step("CPPP cross-check", cross_check_cppp, con, folder, stamp)
    step("Names", name_table, con, folder)
    step("Re-issued tenders", trace_reissues, con, folder)
    peers = step("Comparison groups", build_peers, con, folder)
    shares = step("Buyer shares", buyer_shares, con, folder)
    counts = step("Indicators", run_indicators, folder, cppp, stages, peers, shares)
    from .investigations import build as build_investigations
    step("Investigation discoveries", build_investigations, con, folder, stamp)
    con.close()
    for name in ("tender_base", "ledger_base", "ledger_ocp"):
        (folder / f"{name}.parquet").unlink()
    shutil.rmtree(folder / "tmp", ignore_errors=True)
    (folder / "run.json").write_text(json.dumps({"processed_at": stamp.isoformat() + "Z", "normaliser_version": nz.VERSION, "link_version": LINK_VERSION, "rules_sha256": CONFIG_SHA, "sample": sample,
                                                 "sources": sources, "assam_date_orders": orders}, indent=2, ensure_ascii=False), encoding="utf-8")
    old = OUT.with_name(OUT.name + "_old")
    shutil.rmtree(old, ignore_errors=True)
    if OUT.exists():
        OUT.rename(old)
    folder.rename(OUT)
    shutil.rmtree(old, ignore_errors=True)
    for (code, state), n in sorted(counts.items()):
        print(f"  {code:4} {state:15} {n:,}")


if __name__ == "__main__":
    main()
