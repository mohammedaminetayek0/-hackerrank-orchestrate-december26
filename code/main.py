import csv
import csv
import json
import os
import sqlite3
import time
from pathlib import Path
from google import genai
from google.genai import types

ROOT = Path(".")
DS = ROOT / "dataset"
OUT_CSV = ROOT / "output.csv"
REQ_CSV = DS / "marketing_requests.csv"

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "allocations_json": {"type": "STRING"},
        "unallocated_budget_usd": {"type": "NUMBER"},
        "decision_metrics_json": {"type": "STRING"},
        "creative_recommendations_json": {"type": "STRING"},
        "comparisons_json": {"type": "STRING"},
        "evidence_refs_json": {"type": "STRING"},
        "rationale": {"type": "STRING"},
    },
    "required": [
        "allocations_json",
        "unallocated_budget_usd",
        "decision_metrics_json",
        "creative_recommendations_json",
        "comparisons_json",
        "evidence_refs_json",
        "rationale",
    ],
}


def load_context(campaign_id: str, as_of: str) -> str:
    parts = []
    briefs_dir = DS / "campaign_briefs"
    if briefs_dir.exists():
        for brief in sorted(briefs_dir.glob("*.md")):
            txt = brief.read_text(encoding="utf-8", errors="replace")
            if campaign_id and (campaign_id in txt or brief.stem in campaign_id):
                parts.append(f"[BRIEF {brief.name}]\n{txt[:2500]}")

    for db_path in sorted(DS.glob("*.sqlite")):
        try:
            conn = sqlite3.connect(str(db_path))
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            tables = [
                r[0]
                for r in cur.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            ]
            for t in tables:
                cols = [
                    r[1] for r in cur.execute(f'PRAGMA table_info("{t}")').fetchall()
                ]
                where, params = [], []
                if "campaign_id" in cols and campaign_id:
                    where.append("campaign_id = ?")
                    params.append(campaign_id)
                for dc in ("as_of", "reported_on", "date", "created_at"):
                    if dc in cols and as_of:
                        where.append(f"({dc} <= ? OR {dc} IS NULL)")
                        params.append(as_of)
                        break
                sql = (
                    f'SELECT * FROM "{t}"'
                    + (" WHERE " + " AND ".join(where) if where else "")
                    + " LIMIT 40"
                )
                rows = [dict(r) for r in cur.execute(sql, params).fetchall()]
                if rows:
                    parts.append(
                        f"[DB {db_path.name}.{t}]\n"
                        + json.dumps(rows, default=str)[:3000]
                    )
            conn.close()
        except Exception as e:
            parts.append(f"[DB {db_path.name} err: {e}]")

    return "\n\n".join(parts)[:18000]


def call_gemini(client: genai.Client, prompt: str) -> dict:
    models = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
    for attempt in range(8):
        model = models[attempt % len(models)]
        try:
            resp = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=SCHEMA,
                    temperature=0.1,
                ),
            )
            return json.loads(resp.text)
        except Exception as e:
            wait = min(90, 6 * (2 ** min(attempt, 4)))
            print(f"Retry ({model}, attempt {attempt+1}) in {wait}s: {e}", flush=True)
            time.sleep(wait)

    return {
        "allocations_json": "[]",
        "unallocated_budget_usd": 0.0,
        "decision_metrics_json": "{}",
        "creative_recommendations_json": "[]",
        "comparisons_json": "[]",
        "evidence_refs_json": "[]",
        "rationale": "Fallback after retries.",
    }


def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")

    client = genai.Client(api_key=api_key)
    spec_path = DS / "output_json.md"
    out_json_spec = (
        spec_path.read_text(encoding="utf-8", errors="replace")[:3000]
        if spec_path.exists()
        else ""
    )

    fieldnames = [
        "case_id",
        "allocations_json",
        "unallocated_budget_usd",
        "decision_metrics_json",
        "creative_recommendations_json",
        "comparisons_json",
        "evidence_refs_json",
        "rationale",
    ]

    done = set()
    if OUT_CSV.exists():
        with OUT_CSV.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("case_id"):
                    done.add(r["case_id"])

    write_header = not OUT_CSV.exists() or OUT_CSV.stat().st_size == 0
    with REQ_CSV.open("r", encoding="utf-8", newline="") as f_in, OUT_CSV.open(
        "a", encoding="utf-8", newline=""
    ) as f_out:
        writer = csv.DictWriter(f_out, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()

        for row in csv.DictReader(f_in):
            cid = row.get("case_id", "")
            if not cid or cid in done:
                continue

            camp = row.get("campaign_id", "")
            as_of = row.get("as_of", "")
            ctx = load_context(camp, as_of)

            prompt = (
                f"Follow dataset/output_json.md strictly:\n{out_json_spec}\n\n"
                f"Request row:\n{json.dumps(row, default=str)}\n\n"
                f"Filtered context (as_of={as_of}):\n{ctx}\n\n"
                "Return JSON with stringified JSON fields where *_json is specified."
            )

            res = call_gemini(client, prompt)
            out_row = {"case_id": cid}
            for k in fieldnames[1:]:
                val = res.get(k, "")
                if k.endswith("_json") and not isinstance(val, str):
                    val = json.dumps(val, default=str)
                out_row[k] = val

            writer.writerow(out_row)
            f_out.flush()
            done.add(cid)
            print(f"Saved {cid} ({len(done)})", flush=True)
            time.sleep(5)


if __name__ == "__main__":
    main()


