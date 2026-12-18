#!/usr/bin/env python
"""Predict a job title for each record with an LLM, then code it to SOC with NIOCCS.

Examples (run from the repository root):

    # Claude, one request per record
    export ANTHROPIC_API_KEY=...
    python scripts/predict_titles.py sir examples/synthetic/sir_synthetic.csv \
        output/sir_claude.csv --provider anthropic --model claude-sonnet-5-5

    # OpenAI through the Batch API (about half price; can take up to 24 hours,
    # rerun the same command to resume waiting)
    export OPENAI_API_KEY=...
    python scripts/predict_titles.py fatality examples/synthetic/fatality_synthetic.csv \
        output/fatality_openai.csv --provider openai --model gpt-6-luna --batch

    # Gemini on Vertex AI with your own Google Cloud project
    gcloud auth application-default login
    python scripts/predict_titles.py sir examples/synthetic/sir_synthetic.csv \
        output/sir_gemini.csv --provider vertex --model gemini-4-hydrogen --project YOUR_PROJECT

The output has every input column plus custom_id, Predicted_Job_Title, the
NIOCCS industry and occupation codes, titles and probabilities, and a Status.
Input and output may be .csv or .xlsx.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nioccs_llm.pipeline import COLUMNS, assemble, load_records, write_table  # noqa: E402
from nioccs_llm.providers import run_batch, run_direct  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("dataset", choices=sorted(COLUMNS), help="record layout of the input file")
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--provider", required=True, choices=["anthropic", "openai", "vertex"])
    p.add_argument("--model", required=True)
    p.add_argument("--batch", action="store_true", help="use the provider's Batch API (anthropic, openai)")
    p.add_argument("--temperature", type=float, default=None,
                   help="sampling temperature; leave unset for models that only accept their default")
    p.add_argument("--project", help="Google Cloud project id (vertex)")
    p.add_argument("--location", default="global", help="Vertex AI location (vertex)")
    p.add_argument("--workers", type=int, default=4, help="parallel requests in direct mode")
    a = p.parse_args()

    table, records = load_records(a.input, a.dataset)
    print(f"{len(table)} rows read, {len(records)} with every required field")
    if a.batch:
        state = a.output.with_suffix(a.output.suffix + ".batch.json")
        a.output.parent.mkdir(parents=True, exist_ok=True)
        titles = run_batch(records, a.provider, a.model, state, a.temperature)
    else:
        titles = run_direct(records, a.provider, a.model, a.temperature, a.project, a.location, a.workers)
    out = assemble(table, records, titles, a.dataset)
    write_table(out, a.output)
    print(f"wrote {a.output}: " + ", ".join(f"{k} {v}" for k, v in out.Status.value_counts().items()))


if __name__ == "__main__":
    main()
