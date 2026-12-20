"""Document-level retrieval regression benchmark, isolated from user data."""

import json
import tempfile
from pathlib import Path

import ledger
import rag

queries = [
    ("Interest earned on deposits", "s2 s3"),
    ("Bay Bank interest income", "s2"),
    ("Union Bank annual statement", "s3"),
    ("Box 1a ordinary dividends", "s4 s5"),
    ("Atlas dividends", "s4"),
    ("Pioneer ordinary dividends", "s5"),
    ("Employer wages", "s0 s1"),
    ("Harbor W-2", "s0"),
    ("Northstar box 1 wages", "s1"),
    ("Mortgage interest paid", "s8"),
    ("Summit 1098", "s8"),
    ("College tuition payments", "s9"),
    ("1098-T educational expenses", "s9"),
    ("Investment sales proceeds", "s6 s7"),
    ("Atlas 1099-B", "s6"),
    ("Pioneer 1099-B", "s7"),
    ("Schedule B instructions", "g0"),
    ("Capital gains and losses", "g1"),
    ("Profit or Loss From Business", "g2"),
    ("Supplemental Income and Loss", "g3"),
    ("Foreign accounts and trusts Schedule B", "g0"),
    ("Schedule D instructions", "g1"),
    ("Schedule C business", "g2"),
    ("Rental real estate Schedule E", "g3"),
    ("Both bank statements 1099-INT", "s2 s3"),
]


def run():
    with tempfile.TemporaryDirectory() as tmp:
        ledger.DB = Path(tmp) / "test.db"
        from main import documents

        ledger.seed()
        with ledger.db() as c:
            serial = json.dumps(documents(c, "demo", 2025))
        report = [
            "# Financial document retrieval",
            "",
            "25 synthetic and IRS queries, document-level labels. Recall counts distinct expected documents in the first five passages. MRR rewards the first correct rank.",
            "",
            "| Split | Rerank | Chunks | Recall@5 | MRR@5 |",
            "|---|---|---|---|---|",
        ]
        failures = []
        for s in ["fixed", "semantic"]:
            for rerank in [False, True]:
                rec = rr = 0
                for q, gold in queries:
                    r = rag.retrieve(
                        dict(
                            q=q,
                            serial=serial,
                            strategy=s,
                            rerank=rerank,
                            mode="hybrid",
                            k=5,
                            cloud=False,
                        )
                    )
                    ids = [h["id"] for h in r["hits"]]
                    expected = set(gold.split())
                    rec += len(expected.intersection(ids)) / len(expected)
                    rr += next(
                        (1 / i for i, x in enumerate(ids, 1) if x in expected), 0
                    )
                    if expected.difference(ids):
                        failures.append(
                            f"- {s}, rerank {rerank}, {q} missed {sorted(expected.difference(ids))}"
                        )
                report.append(
                    f"| {s} | {rerank} | {r['count']} | {rec / len(queries):.1%} | {rr / len(queries):.3f} |"
                )
                print(report[-1], flush=True)
        Path("docs/benchmark.md").write_text(
            "\n".join(
                report
                + ["", "## Missed sources", ""]
                + (failures or ["None in this sample."])
            )
        )


if __name__ == "__main__":
    run()
