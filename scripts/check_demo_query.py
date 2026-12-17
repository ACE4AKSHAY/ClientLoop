"""Run the fictional order query in an isolated PostgreSQL temporary table."""

import os
from pathlib import Path
from statistics import median

import psycopg
from dotenv import load_dotenv
from psycopg.conninfo import conninfo_to_dict

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
params = conninfo_to_dict(os.environ["DATABASE_URL"])
if os.getenv("APP_MODE") != "local" or params.get("host") not in {"127.0.0.1", "localhost"}:
    raise SystemExit("This rehearsal runs only on local PostgreSQL.")

query = """select sum(amount) from pg_temp.demo_orders
         where merchant=42 and state='paid' and day_number>=120"""


def measure(db):
    actual = db.execute(query).fetchone()[0]
    runs = [db.execute("explain (analyze,format json) " + query).fetchone()[0][0] for _ in range(5)]
    print(
        "Total",
        actual,
        "| Scan",
        runs[-1]["Plan"]["Plans"][0]["Node Type"],
        "| Median of 5",
        median(r["Execution Time"] for r in runs),
        "ms",
    )
    return actual


with psycopg.connect(**params) as db:
    db.execute("set local statement_timeout='15s'")
    db.execute("""create temporary table demo_orders on commit drop as
        select n%1000 merchant, case when n%3=0 then 'paid' else 'pending' end state,
        n%365 day_number,n%997 amount from generate_series(1,200000) as n""")
    db.execute("analyze pg_temp.demo_orders")
    expected = sum(n % 997 for n in range(42, 200001, 1000) if n % 3 == 0 and n % 365 >= 120)
    before = measure(db)
    db.execute(
        "create index on pg_temp.demo_orders (merchant,day_number) include (amount) where state='paid'"
    )
    after = measure(db)
    if before != expected or after != expected:
        raise SystemExit("Unexpected aggregate. Investigate before verifying the case.")
    print("Both totals match the independent reference calculation.")
