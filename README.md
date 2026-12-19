# NIOCCS occupation coding with LLM-prepared inputs

This repository holds the code for a method that assigns occupation codes (SOC 2018) to workplace injury and fatality records. The NIOSH Industry and Occupation Computerized Coding System (NIOCCS) expects a job title and an industry as input, but many injury records contain only a free-text narrative of what the worker was doing. In this method, a large language model first reads the record and writes a short job title, which is then sent to the NIOCCS web API together with the employer's NAICS industry code.

The method was developed by George Mason University in collaboration with the Virginia Department of Labor and Industry.

This is research code. It is not an official NIOSH tool.

## Method

1. **Job title.** For each record, an LLM gets the narrative, the employer's NAICS code and the establishment name, and is asked for the most likely job title, or "Unknown" when the record does not say enough (prompts in `prompts/`).
2. **SOC code.** The job title and the NAICS code are sent to the NIOCCS web API, which returns the most likely SOC occupation and NAICS industry codes with probabilities. Titles that are "Unknown" are not sent.

The same prompts and the same two steps are used whichever LLM writes the job title, so models can be compared on equal terms. Runners are included for Claude (Anthropic API), OpenAI models, and Gemini on Google Cloud Vertex AI.

## Results

### Published reference: NIOCCS on job-title text

NIOCCS is built for job titles that people write themselves. Its published accuracy on that kind of input:

| Dataset | Input to NIOCCS | Reference codes | Detailed occupation (6-digit) | Major group (2-digit) |
|---|---|---|---|---|
| National Violent Death Reporting System, suicide deaths age 16+, 2010–2017 ([Davis et al. 2021](https://doi.org/10.1002/ajim.23292)) | Occupation text from the death certificate | Death-certificate occupation codes assigned by coders, crosswalked to SOC 2010 | 69% agreement (n = 3,643, kappa 0.68) | 76% agreement (n = 5,740, kappa 0.74) |

These reference codes are themselves coder judgments, not a true gold standard. Injury and fatality narratives are a harder input: they describe what happened, not the job.

### Virginia DOLI records: LLM job title + NIOCCS

**Dataset:** 723 Virginia records: 390 fatality and catastrophe investigations (2014–2025) and 333 OSHA severe injury reports (2015–2025). The records are not included in this repository.

Every model got the same prompts (`prompts/`) and the same NIOCCS step. The original pipeline used GPT-4o-mini; its 722 labelled results were checked by hand by the project team (correct, incorrect, or unsure / not enough information).

| Model | Records coded (of 723) | Manual review: correct among records judged | Same detailed code as GPT-4o-mini | Same major group as GPT-4o-mini | API cost for the run |
|---|---|---|---|---|---|
| GPT-4o-mini (original pipeline) | 679 | 90.3% (547 of 606) | – | – | not recorded |
| Claude Sonnet 5.5 | 688 | not yet reviewed | 59.1% | 79.9% | $0.40 (Batch API) |
| Gemini 4 Hydrogen | 606 | not yet reviewed | 64.4% | 82.0% | $3.67 |
| GPT-6 Luna | pending | pending | pending | pending | – |

- **Records coded** counts records that received an occupation code; the rest got "Unknown" from the model or "Insufficient Information" from NIOCCS. Gemini 4 Hydrogen answers "Unknown" much more often than the others.
- **Agreement columns** compare each model with GPT-4o-mini on the records both coded. Where a model chose the same code as GPT-4o-mini, the manual review marked 94% of those codes correct (Claude Sonnet 5.5: 326 of 346; Gemini 4 Hydrogen: 335 of 358). Disagreements are not errors by themselves: the manual review only covered GPT-4o-mini's codes, so a different code from another model is unscored, not wrong.
- **Manual review** is the project team's judgment of whether the code was a plausible occupation for the worker. It was not always a check of the most specific code, so it reads more like "a plausible occupation" than exact-code accuracy. An independent review of every model's codes at both levels, exact and plausible, is in progress and will be added here.
- Claude Sonnet 5.5 and GPT-6 Luna accept only their default temperature, so they ran at the default; GPT-4o-mini and Gemini 4 Hydrogen ran at 0.2.

### Separate check: shortening long job titles

NIOCCS works best with short titles, but the prompt does not fix a length. This separate run (not part of the table above, whose prompt is the same for every model) asked each model to shorten its own titles longer than three words, then re-ran NIOCCS:

| Model | Titles longer than 3 words | SOC code changed after shortening |
|---|---|---|
| GPT-4o-mini | 4 | 1 |
| Claude Sonnet 5.5 | 71 | 18 |
| Gemini 4 Hydrogen | 4 | 0 |

Long titles matter mainly for Claude Sonnet 5.5, which sometimes returns a title with a qualifier or an explanation.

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

## How to use it

The steps below take you from a fresh copy of the repository to coded records. Steps 1–4 use the made-up example data, so you can check that everything works before using your own records.

### Step 1: Install

You need Python 3.10 or newer.

```bash
git clone https://github.com/gmu-cil/nioccs-llm-autocoder.git
cd nioccs-llm-autocoder
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The NIOCCS web API is free and needs no account.

### Step 2: Give it access to one LLM

You only need one provider. Pick the one you have an account with and set its credentials in your terminal. Keys are read from environment variables only: do not write a key into any file in this folder.

| Provider | What you need | Command |
|---|---|---|
| Anthropic (Claude) | An API key from the Claude Console | `export ANTHROPIC_API_KEY=your-key` |
| OpenAI | An API key from the OpenAI platform | `export OPENAI_API_KEY=your-key` |
| Google Vertex AI (Gemini) | A Google Cloud project with the Vertex AI API enabled, and the gcloud CLI | `gcloud auth application-default login` (then pass `--project YOUR_PROJECT_ID` when you run) |

### Step 3: Run it on the example data

`examples/synthetic/` holds 24 made-up fatality records and 24 made-up severe injury records. **They are not real records**: they are generated from a dozen hand-written scenarios with fictional employers by `examples/synthetic/make_synthetic_data.py`. One scenario is deliberately too vague to code, to show what happens then.

Pick the line for your provider:

```bash
# Claude
python scripts/predict_titles.py sir examples/synthetic/sir_synthetic.csv output/sir_test.csv \
    --provider anthropic --model claude-sonnet-5-5

# OpenAI
python scripts/predict_titles.py sir examples/synthetic/sir_synthetic.csv output/sir_test.csv \
    --provider openai --model gpt-4o-mini --temperature 0.2

# Gemini on Vertex AI
python scripts/predict_titles.py sir examples/synthetic/sir_synthetic.csv output/sir_test.csv \
    --provider vertex --model gemini-4-hydrogen --project YOUR_PROJECT_ID --temperature 0.2
```

It takes a minute or two and prints a summary such as `wrote output/sir_test.csv: OK 22, No title 2`. The two "No title" rows are the deliberately vague records: the model answered "Unknown", so nothing was sent to NIOCCS. Open `output/sir_test.csv` to see the job title and SOC code for each record (columns are described under Output below).

For the fatality layout, use `fatality` and `examples/synthetic/fatality_synthetic.csv` instead.

### Step 4: Score the results

The example data comes with a made-up reference SOC code for each record, so you can see how scoring works:

```bash
python scripts/score.py output/sir_test.csv --reference examples/synthetic/sir_reference_soc.csv
```

```
agreement with reference codes: 22 records compared, 0 without a predicted code
  detailed (6-digit)        21 / 22 = 95.5%
  broad                     22 / 22 = 100.0%
  minor                     22 / 22 = 100.0%
  major group (2-digit)     22 / 22 = 100.0%
```

Each line is the share of records whose predicted SOC code matches the reference at that level of the SOC hierarchy: the full detailed code (for example 47-2181 Roofers), the broad occupation (47-218), the minor group (47-2) or the major group (47, Construction and Extraction). Records with no reference code are skipped; records with no predicted code count as misses.

To see how two runs differ (for example two models on the same file), compare them directly:

```bash
python scripts/score.py output/run_a.csv --compare output/run_b.csv
```

### Step 5: Use your own records

1. **Save your records as a CSV or Excel (.xlsx) file** in one of the two layouts below. Column names must match exactly (rename your columns if needed); any other columns are carried through to the output unchanged.

   | `dataset` | Required columns |
   |---|---|
   | `fatality` | `What was the employee doing just before the incident occurred?`, `What happened?`, `Insp Site NAICS`, `Estab Name/DBA` |
   | `sir` | `Final Narrative`, `Primary NAICS`, `Employer` |

   NAICS codes should be 6 digits. Rows with an empty required field are kept in the output with the status `Missing input`.

2. **Try a few rows first.** Copy 10–20 rows into a small file and run it, to check the columns and the cost before running everything.

3. **Run the whole file**, with the same command as in Step 3 and your own paths:

   ```bash
   python scripts/predict_titles.py sir my_records.csv output/my_records_coded.csv \
       --provider anthropic --model claude-sonnet-5-5
   ```

4. **For large files, use batch mode** (Anthropic and OpenAI only): add `--batch`. Requests are about half the price but results can take up to 24 hours. If the command stops before the batch is done, run the same command again: it resumes waiting for the same batch instead of submitting a new one.

5. **If you have reference codes** (for example from trained coders), put them in a CSV with the columns `custom_id` and `reference_soc` and score with Step 4. `custom_id` is `<dataset>-<row number>`, counting data rows from 0 (the output file shows it for every row).

Notes:

- Every record is sent to the LLM provider you choose, and every job title with its NAICS code is sent to the NIOCCS web API. Only use records you are allowed to share with those services.
- Some newer models accept only their default sampling temperature; leave `--temperature` out for those (the original pipeline used 0.2 where it is accepted).
- `--workers` sets how many requests run at once in direct mode (default 4); lower it if you hit rate limits.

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
