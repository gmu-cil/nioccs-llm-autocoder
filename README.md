# NIOCCS occupation coding with LLM-prepared inputs

This repository holds the code for a method that assigns occupation codes (SOC 2018) to workplace injury and fatality records. The NIOSH Industry and Occupation Computerized Coding System (NIOCCS) expects a job title and an industry as input, but many injury records contain only a free-text narrative of what the worker was doing. In this method, a large language model first reads the record and writes a short job title, which is then sent to the NIOCCS web API together with the employer's NAICS industry code.

The method was developed by George Mason University in collaboration with the Virginia Department of Labor and Industry.

This is research code. It is not an official NIOSH tool.

## Method

1. **Job title.** For each record, an LLM gets the narrative, the employer's NAICS code and the establishment name, and is asked for the most likely job title, or "Unknown" when the record does not say enough (prompts in `prompts/`).
2. **SOC code.** The job title and the NAICS code are sent to the NIOCCS web API, which returns the most likely SOC occupation and NAICS industry codes with probabilities. Titles that are "Unknown" are not sent.

The same prompts and the same two steps are used whichever LLM writes the job title, so models can be compared on equal terms. Runners are included for Claude (Anthropic API), OpenAI models, and Gemini on Google Cloud Vertex AI.

## Repository contents

| Path | What it is |
|---|---|
| `scripts/predict_titles.py` | Runs both steps on an input file and writes the results |
| `scripts/score.py` | Scores results against reference SOC codes, or compares two runs, at the detailed, broad, minor and major group levels |
| `nioccs_llm/pipeline.py` | Input layouts, prompt building and the NIOCCS lookup |
| `nioccs_llm/providers.py` | LLM calls: direct requests for all three providers, Batch API for Anthropic and OpenAI |
| `prompts/` | The job-title prompts for the two record layouts |
| `examples/synthetic/` | A small made-up data set for trying the pipeline; see "Try it on synthetic data" |

No real report-level data is included.

## Input layouts

Two layouts are supported; the column names must match. Other columns are kept as they are.

| `dataset` | Required columns |
|---|---|
| `fatality` | `What was the employee doing just before the incident occurred?`, `What happened?`, `Insp Site NAICS`, `Estab Name/DBA` |
| `sir` | `Final Narrative`, `Primary NAICS`, `Employer` |

NAICS codes should be 6 digits. Rows with an empty required field are kept in the output with the status `Missing input`.

## Install

```bash
git clone https://github.com/gmu-cil/nioccs-llm-autocoder.git
cd nioccs-llm-autocoder
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Credentials are read from the environment only; never put a key in a file inside the repository.

| Provider | Credentials |
|---|---|
| `anthropic` | `ANTHROPIC_API_KEY` |
| `openai` | `OPENAI_API_KEY` |
| `vertex` | Google Cloud application-default credentials (`gcloud auth application-default login`) and `--project` |

## Try it on synthetic data

`examples/synthetic/` holds 24 made-up fatality records and 24 made-up severe injury records, with a made-up reference SOC code for each. **They are not real records**: they are generated from a dozen hand-written scenarios with fictional employers by `examples/synthetic/make_synthetic_data.py`. One scenario is deliberately too vague to code, to show the "Unknown" path.

```bash
export ANTHROPIC_API_KEY=...
python scripts/predict_titles.py sir examples/synthetic/sir_synthetic.csv \
    output/sir_claude.csv --provider anthropic --model claude-sonnet-5-5
python scripts/score.py output/sir_claude.csv --reference examples/synthetic/sir_reference_soc.csv
```

Other providers:

```bash
# OpenAI, through the Batch API (rerun the same command to resume waiting)
python scripts/predict_titles.py fatality examples/synthetic/fatality_synthetic.csv \
    output/fatality_openai.csv --provider openai --model gpt-6-luna --batch

# Gemini on Vertex AI, in your own Google Cloud project
python scripts/predict_titles.py sir examples/synthetic/sir_synthetic.csv \
    output/sir_gemini.csv --provider vertex --model gemini-4-hydrogen --project YOUR_PROJECT
```

Each run makes one LLM request per record (or one batch) and one NIOCCS request per job title. Some newer models accept only their default sampling temperature; leave `--temperature` unset for those.

## Output

Every input column, plus:

| Column | Description |
|---|---|
| `custom_id` | `<dataset>-<row number>`, used to match results with reference codes |
| `Predicted_Job_Title` | Job title written by the LLM |
| `NAICSCode`, `NAICSTitle`, `NAICSProbability` | Industry code returned by NIOCCS |
| `SOCCode`, `SOCTitle`, `SOCProbability` | Occupation code returned by NIOCCS |
| `Scheme` | Classification scheme used by NIOCCS |
| `Status` | `OK`, `No title`, `No SOC match`, `Missing input`, or a NIOCCS error |

## Limitations

- **No gold standard.** Injury narratives rarely state the worker's job, so there is no true occupation to score against; evaluations rely on manual review, and reviewers can differ on how specific a code must be to count as correct.
- **Short titles work best.** NIOCCS is designed for job titles of a few words. Some models occasionally return longer titles or explanations despite the prompt, which can change the code NIOCCS returns.
- **External services.** Both steps call outside services (the LLM provider and NIOCCS), whose behavior can change over time. Do not send records you are not allowed to share with those services.

## Related repository

- [gmu-cil/oiics-llm-autocoder](https://github.com/gmu-cil/oiics-llm-autocoder): OIICS coding of severe injury reports with LLM-rewritten narratives.

## License

No license has been added yet.

## Acknowledgement

This work was funded by the Virginia Department of Labor and Industry (VDOLI) through the Mason-DOLI Innovation Lab at George Mason University.
