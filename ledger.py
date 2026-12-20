import csv
import hashlib
import io
import json
import os
import random
import re
import sqlite3
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException

DB = Path(os.getenv("LEDGER_DB", ".local/ledger.db"))
items = [
    "Employment income",
    "Bank interest",
    "Dividend statements",
    "Brokerage sales",
    "Mortgage statement",
    "Education records",
    "Donation receipts",
    "Other income records",
]


def db():
    DB.parent.mkdir(exist_ok=True)
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def seed():
    with db() as c:
        c.executescript("""
        create table if not exists tx(id text primary key,space text,date text,merchant text,amount integer,category text,account text,flag integer default 0);
        create table if not exists docs(id text primary key,space text,year integer,name text,pages text,url text);
        create table if not exists checks(space text,year integer,idx integer,done integer,primary key(space,year,idx));
        """)
        for i, g in enumerate(json.loads(Path("data/guides.json").read_text())):
            c.execute(
                "insert or replace into docs values(?,'demo',2025,?,?,?)",
                (f"g{i}", g["name"], json.dumps(g["pages"]), g["url"]),
            )

        if c.execute("select count(*) from tx where space='demo'").fetchone()[0]:
            return
        rng = random.Random(42)
        shops = [
            ("Green Market", "Groceries"),
            ("City Transit", "Transport"),
            ("Bayside Cafe", "Dining"),
            ("North Pier", "Shopping"),
            ("Cove Power", "Utilities"),
            ("Ocean Pharmacy", "Health"),
            ("Streamwave", "Subscriptions"),
            ("Bay Books", "Shopping"),
        ]
        for m, income in enumerate(
            [6500, 7200, 8100, 7400, 8800, 9000, 10200, 7700, 6800, 7000, 8200, 9100], 1
        ):

            def add(i, d, merchant, value, category, acct="Checking"):
                c.execute(
                    "insert into tx values(?,?,?,?,?,?,?,0)",
                    (
                        f"d{m}-{i}",
                        "demo",
                        f"2025-{m:02}-{d:02}",
                        merchant,
                        value,
                        category,
                        acct,
                    ),
                )

            add(0, 27, "Harbor Payroll", income * 100, "Income")
            add(1, 1, "Marina Apartments", -210000, "Housing")
            spend = [
                4700,
                4500,
                6200,
                5100,
                6300,
                6400,
                7800,
                6200,
                5900,
                6100,
                5600,
                6600,
            ][m - 1]
            weights = [rng.randint(5, 95) for _ in range(124)]
            remaining = (spend - 2100) * 100
            for i, w in enumerate(weights):
                shop, cat = shops[rng.randrange(8)]
                val = (
                    round((spend - 2100) * 100 * w / sum(weights))
                    if i < 123
                    else remaining
                )
                remaining -= val
                add(i + 2, rng.randint(1, 28), shop, -val, cat, "Visa")
        for i in range(6):
            c.execute("insert into checks values('demo',2025,?,1)", (i,))
        forms = [
            ("Harbor • W-2", "Box 1 Wages", 72000),
            ("Northstar • W-2", "Box 1 Wages", 24000),
            ("Bay Bank • 1099-INT", "Box 1 Interest income", 850),
            ("Union Bank • 1099-INT", "Box 1 Interest income", 600),
            ("Atlas • 1099-DIV", "Box 1a Ordinary dividends", 1200),
            ("Pioneer • 1099-DIV", "Box 1a Ordinary dividends", 800),
            ("Atlas • 1099-B", "Box 1d Proceeds", 3400),
            ("Pioneer • 1099-B", "Box 1d Proceeds", 2800),
            ("Summit • 1098", "Box 1 Mortgage interest", 7200),
            ("College • 1098-T", "Box 1 Tuition payments", 3200),
        ]
        for i, (name, field, val) in enumerate(forms):
            pages = [
                f"Synthetic statement | 2025 | {name}\n{field}: ${val:,.2f}\nUSD • Annual summary"
            ]
            c.execute(
                "insert into docs values(?,'demo',2025,?,?, '')",
                (f"s{i}", name, json.dumps(pages)),
            )


def digest(b):
    return hashlib.sha256(b).hexdigest()


def category(name, amount):
    for word, cat in [
        ("market|grocery", "Groceries"),
        ("uber|transit|gas", "Transport"),
        ("rent", "Housing"),
        ("cafe|restaurant", "Dining"),
    ]:
        if re.search(word, name, re.I):
            return cat
    return "Income" if amount > 0 else "Other"


def parse_csv(b):
    rows = []
    for i, r in enumerate(csv.DictReader(io.StringIO(b.decode("utf-8-sig"))), 2):
        r = {k.strip().lower(): (v or "").strip() for k, v in r.items() if k}
        try:
            date = next(
                datetime.strptime(r["date"], f).date().isoformat()
                for f in ["%Y-%m-%d", "%m/%d/%Y"]
                if re.fullmatch(
                    r"\d{4}-\d\d-\d\d"
                    if f.startswith("%Y")
                    else r"\d{1,2}/\d{1,2}/\d{4}",
                    r["date"],
                )
            )
            merchant = r.get("merchant") or r["description"]
            amt = (
                Decimal(
                    r["amount"]
                    .replace(",", "")
                    .replace("$", "")
                    .replace("(", "-")
                    .replace(")", "")
                )
                * 100
            )
            if (
                not merchant
                or not amt.is_finite()
                or abs(amt) > 10**13
                or amt != int(amt)
            ):
                raise ValueError
            account = r.get("account") or "Checking"
            key = digest(
                json.dumps(
                    [date, merchant, int(amt), account, r.get("id", "")]
                ).encode()
            )
            rows.append(
                (
                    key,
                    "private",
                    date,
                    merchant,
                    int(amt),
                    r.get("category") or category(merchant, amt),
                    account,
                )
            )
        except Exception:
            raise HTTPException(
                422,
                f"Check row {i}. Expected Date, Description or Merchant, and signed Amount.",
            )
    if not rows or len(rows) > 20000:
        raise HTTPException(422, "Provide 1–20,000 transaction rows.")
    return rows


@lru_cache
def reader():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def extract(b):
    import pymupdf as pdf

    with pdf.open(stream=b) as doc:
        if doc.needs_pass or len(doc) > 40:
            raise HTTPException(422, "Use an unlocked document up to 40 pages.")
        pages = []
        for p in doc:
            text = p.get_text(sort=True).strip()
            if len(text) < 15:
                scale = min(2, 2200 / max(p.rect.width, p.rect.height))
                lines, _ = reader()(
                    p.get_pixmap(matrix=pdf.Matrix(scale, scale)).tobytes("png")
                )
                text = "\n".join(l[1] for l in lines or []) or text
            elif doc.is_pdf:
                for table in p.find_tables().tables:
                    rows = table.extract()
                    if rows:
                        text += "\n[[TABLE]]\n" + "\n".join(
                            " | ".join((v or "").replace("\n", " ") for v in row)
                            for row in rows
                        )
            pages.append(text)
        if not any(pages):
            raise ValueError
        return pages
