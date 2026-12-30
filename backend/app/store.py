"""Read-only access to the processed Parquet files through DuckDB. Every query uses bound parameters."""
import json
import os
from pathlib import Path

import duckdb
import yaml

from engine.indicators import win_sql

DATA = Path(os.environ.get("PROOFLINE_DATA", Path(__file__).parents[2] / "data" / "processed"))
TABLES = ("tender", "bid", "award", "ledger", "raw_record", "indicator", "peer", "cppp", "name", "link", "buyer", "ocp131", "reissue")
DERIVED = ('project_family','family_membership','evaluation_comparison','reissue_timing')

if not (DATA / "run.json").exists():
    raise SystemExit(f"No processed data in {DATA}. Build it first: python -m pipeline.run")

DB = duckdb.connect()
DB.execute("set memory_limit='500MB'; set threads=4")
for t in TABLES:
    DB.execute(f"create view {t} as select * from '{(DATA / f'{t}.parquet').as_posix()}'")
for t in DERIVED:
    if (DATA / f'{t}.parquet').exists():
        DB.execute(f"create view {t} as select * from '{(DATA / f'{t}.parquet').as_posix()}'")
RUN = json.loads((DATA / "run.json").read_text(encoding="utf-8"))
# Small enough to keep in memory, and joined on nearly every request.
DB.execute("""create table brief as select i.ocid, list(i.code order by i.code) filter (where i.state = 'TRIGGERED') triggered,
    count(*) filter (where i.state = 'NOT_TRIGGERED') not_triggered, count(*) filter (where i.state = 'CANNOT_COMPUTE') cannot_compute,
    coalesce(any_value(l.quality), 'CLEAR') quality from indicator i left join (
        select ocid, case when bool_or(status = 'CONFLICT') then 'CONFLICT' when bool_or(status = 'INVALID') then 'INVALID' end quality from ledger group by 1) l using (ocid) group by 1""")
# Review tiers, from config/review.yaml. Two flags that measure the same thing are given one name here, so they count once.
REVIEW = yaml.safe_load((Path(__file__).parents[2] / "config" / "review.yaml").read_text(encoding="utf-8"))
_same = {code: group[0] for group in REVIEW["same_evidence"] for code in group}
_name = "case code " + " ".join(f"when '{c}' then '{first}'" for c, first in _same.items()) + " else code end"
_common = ", ".join(f"'{c}'" for c in REVIEW["common"])
DB.execute(f"""create table review as select *, case when flags >= 2 then 'A' when flags = 1 then 'B' when computed > 0 then 'NONE' else 'UNKNOWN' end tier from (
    select ocid, count(distinct {_name}) filter (where state = 'TRIGGERED') flags, count(distinct {_name}) filter (where state = 'TRIGGERED' and code not in ({_common})) rare,
    count(*) filter (where state <> 'CANNOT_COMPUTE') computed from indicator group by 1)""")
DB.execute("create table state_of as select ocid, code, state, reason from indicator")
DB.execute(f"create table win as {win_sql('award', 'tender', 'name')}")
DB.execute("""create table supplier as with x as materialized (select distinct b.name_raw, t.ocid, t.source from bid b join tender t using (ocid)),
    won as (select supplier_id, count(*) wins, sum(counted) as value, count(*) - count(counted) uncounted from win group by 1),
    offered as (select n.supplier_id, count(distinct x.ocid) bids from x join name n using (name_raw, source) group by 1),
    who as (select supplier_id, any_value(display) as name, any_value(caution) caution, count(distinct name_raw) spellings, list_sort(list(distinct source)) sources from name where kind = 'firm' group by 1)
    select who.*, coalesce(wins, 0) wins, value, coalesce(uncounted, 0) uncounted, coalesce(bids, 0) bids from who left join won using (supplier_id) left join offered using (supplier_id)""")


def rows(sql, args=()):
    cur = DB.cursor().execute(sql, list(args))
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def one(sql, args=()):
    found = rows(sql, args)
    return found[0] if found else None


def like(text):
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
