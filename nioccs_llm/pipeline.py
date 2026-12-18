"""Core of the method: build the job-title prompt for each record, and code
job titles to SOC with the NIOCCS web API.

Two record layouts are supported (column names as in the source files):

    fatality: "What was the employee doing just before the incident occurred?",
              "What happened?", "Insp Site NAICS", "Estab Name/DBA"
    sir:      "Final Narrative", "Primary NAICS", "Employer"
"""
import time
from pathlib import Path

import httpx
import pandas as pd

REPO_DIR = Path(__file__).resolve().parents[1]
PROMPT_DIR = REPO_DIR / "prompts"

COLUMNS = {
    "fatality": {
        "doing": "What was the employee doing just before the incident occurred?",
        "incident": "What happened?",
        "naics": "Insp Site NAICS",
        "estab": "Estab Name/DBA",
    },
    "sir": {
        "doing": "Final Narrative",
        "naics": "Primary NAICS",
        "estab": "Employer",
    },
}
SYSTEM_PROMPT = "You are a precise occupational coder."
NIOCCS_URL = "https://wwwn.cdc.gov/nioccs/IOCode"
CODE_COLUMNS = ["NAICSCode", "NAICSTitle", "NAICSProbability", "SOCCode", "SOCTitle", "SOCProbability", "Scheme"]


def read_table(path):
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(path, dtype=str, keep_default_na=False)
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def write_table(df, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() in (".xlsx", ".xls"):
        df.to_excel(path, index=False)
    else:
        df.to_csv(path, index=False)


def load_records(path, dataset):
    """Return (table, records). records is a list of dicts with custom_id, row,
    naics and prompt, one per row that has every required field; rows with a
    missing field get no prompt and are marked "Missing input" later."""
    if dataset not in COLUMNS:
        raise ValueError(f"dataset must be one of {sorted(COLUMNS)}")
    cols = COLUMNS[dataset]
    table = read_table(path)
    missing = set(cols.values()) - set(table.columns)
    if missing:
        raise ValueError("input file is missing columns: " + ", ".join(sorted(missing)))
    template = (PROMPT_DIR / f"{dataset}.txt").read_text(encoding="utf-8")
    records = []
    for i, row in enumerate(table.to_dict("records")):
        fields = {name: str(row[col]).strip() for name, col in cols.items()}
        if all(fields.values()):
            records.append({"custom_id": f"{dataset}-{i}", "row": i, "naics": fields["naics"],
                            "prompt": template.format(**fields)})
    return table, records


def clean_title(text):
    """First non-empty line of the model output, without quotes or a trailing period."""
    for line in (text or "").splitlines():
        line = line.strip().strip('"').strip("'").rstrip(".").strip()
        if line:
            return line
    return ""


def nioccs_lookup(client, naics, title, timeout=15):
    """Code one (industry, job title) pair with the NIOCCS web API; returns the
    top industry and occupation candidates."""
    response = client.get(NIOCCS_URL, params={"i": naics, "o": title, "c": 2}, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    industry = (data.get("Industry") or [{}])[0]
    occupation = (data.get("Occupation") or [{}])[0]
    return {
        "NAICSCode": industry.get("NAICSCode"), "NAICSTitle": industry.get("NAICSTitle"),
        "NAICSProbability": industry.get("NAICSProbability"),
        "SOCCode": occupation.get("SOCCode"), "SOCTitle": occupation.get("SOCTitle"),
        "SOCProbability": occupation.get("SOCProbability"), "Scheme": data.get("Scheme"),
    }


def code_titles(rows, pause=0.2):
    """rows: iterable of (custom_id, naics, title). Titles that are empty or
    "Unknown" are not sent to NIOCCS. Returns {custom_id: result dict}."""
    out = {}
    with httpx.Client(timeout=60) as client:
        for cid, naics, title in rows:
            if not title or title.strip().lower() == "unknown":
                out[cid] = {"Status": "No title"}
                continue
            try:
                result = nioccs_lookup(client, naics, title)
                result["Status"] = "OK" if result.get("SOCCode") else "No SOC match"
            except httpx.HTTPStatusError as e:
                result = {"Status": f"NIOCCS HTTP {e.response.status_code}"}
            except httpx.RequestError:
                result = {"Status": "NIOCCS connection error"}
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                result = {"Status": "NIOCCS invalid response"}
            out[cid] = result
            time.sleep(pause)
    return out


def assemble(table, records, titles, dataset):
    """Join job titles and NIOCCS codes back onto the input table, one output
    row per input row."""
    coded = code_titles((r["custom_id"], r["naics"], titles.get(r["custom_id"], "")) for r in records)
    out = table.copy()
    out.insert(0, "custom_id", [f"{dataset}-{i}" for i in range(len(table))])
    by_row = {r["row"]: r["custom_id"] for r in records}
    out["Predicted_Job_Title"] = [titles.get(by_row.get(i), "") for i in range(len(table))]
    for col in CODE_COLUMNS + ["Status"]:
        out[col] = [coded.get(by_row.get(i), {}).get(col, "") if i in by_row else
                    ("Missing input" if col == "Status" else "") for i in range(len(table))]
    return out
