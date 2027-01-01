# ConflictLens AI

[![CI](https://github.com/MHKhan50/conflictlens-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/MHKhan50/conflictlens-ai/actions/workflows/ci.yml)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25136320.svg)](https://doi.org/10.5281/zenodo.25136320)

**A local-first multi-agent research assistant for conflict-related evidence analysis, civilian protection concerns, and International Humanitarian Law (IHL) research.**

ConflictLens AI is a research prototype. It helps a human researcher organize supplied documents, distinguish claims from corroborated facts, identify uncertainty, and prepare an evidence-linked research brief.

It is **not** a weapon, targeting system, military decision system, legal authority, or real-time operational intelligence tool. It does not recommend attacks, select targets, track combatants, or provide tactical guidance.

## Easy start (no terminal needed)

1. Download this repository (green **Code** button → **Download ZIP**) and unzip it, or clone it.
2. On a Mac, double-click **`start.command`** (the first time, right-click → Open, because it was downloaded).
   On Windows or Linux, run the same steps by hand: `pip install -r requirements.txt` then `streamlit run app.py`.
3. The page opens in your browser.

It uses a free local model through [Ollama](https://ollama.com): install it once and run `ollama pull qwen2.5:7b && ollama pull llama3.1:8b && ollama pull mistral:7b`. Nothing leaves your computer.

## Results: how predictable is next month's conflict violence, district by district?

**Question.** Humanitarian planners often assume that where people were killed last month, people will be killed
next month. How far does that carry, which simple forecast is best, and can any of them see violence coming in a
district that has been quiet?

**Data.** HDX HAPI conflict events (monthly ACLED-derived counts of events and fatalities per admin-2 area) for 14
countries with humanitarian response plans: AFG, BFA, COD, ETH, HTI, MLI, MMR, NGA, PSE, SDN, SOM, SYR, UKR, YEM;
2,446 areas. The raw table is downloaded at run time under the source's terms and is not committed.

**Method.** Target: political-violence fatalities in an area in the next month. Forecasts use only months up to the
current one: *zero* (no deaths), *last* (last month), *mean3* and *mean12* (means of the last 3 and 12 months), and
*ridge* (ridge regression on log counts of the last 12 months, events in the last 3 months and the country, trained
only on months before the test year). Test year: December 2025 to November 2026, 29,352 area-months, 21.7% with any
deaths. Scores: mean absolute error (MAE); AUROC for "any deaths next month"; the share of next month's deaths in
the 5% of area-months each forecast ranks highest; and an *onset* test on area-months with no deaths in the previous
12 months. 95% intervals from 500 resamples of areas. Code: `conflict_study/conflict_study.py`; Kaggle notebook
`notebooks/conflict_forecast_onset_cpu.ipynb`; numbers in `conflict_study/results/summary.json`.

![MAE, AUROC, onset AUROC and AUROC by country](conflict_study/results/conflict_forecast.png)

| Forecast | MAE (95% CI) | AUROC any deaths (95% CI) | Deaths in top 5% ranked | Onset AUROC |
|---|---|---|---|---|
| zero | 5.55 (4.15-7.75) | 0.50 | 5% | 0.50 |
| last | 5.07 (4.39-6.08) | 0.757 (0.745-0.768) | 61.2% | 0.50 |
| mean3 | 4.89 (4.20-5.84) | 0.816 (0.805-0.826) | 62.2% | 0.50 |
| mean12 | 5.82 (4.82-7.09) | 0.850 (0.842-0.859) | 61.0% | 0.50 |
| ridge | **4.21** (3.43-5.33) | **0.863** (0.855-0.871) | 61.2% | **0.58** |

**Findings.**

1. **Violence is extremely concentrated.** 94% of all political-violence deaths in the panel fall in 5% of
   area-months. Every forecast that uses the past captures about 61-62% of next month's deaths in its top 5%.
2. **Ridge ranks best in every year; its lower error does not hold up.** Over four test years (rolling origin,
   below) ridge has the highest AUROC each year, and its paired gain over *mean12*, the strongest baseline, is
   +0.008 to +0.016 with intervals above zero every time. Its MAE advantage over *last* and *mean3* is clear only
   in the latest year; in the three earlier years those intervals include zero. It never puts more deaths into the
   top 5% than *mean3*: for targeting a short list of districts, a three-month average does as well.
3. **MAE rewards saying nothing.** Predicting zero deaths everywhere beats *last* or *mean3* on MAE in 8 of 14
   countries (AFG, COD, MLI, NGA, SDN, SOM, SYR, YEM), because most area-months have no deaths. The 12-month mean
   is worst overall on MAE, and in PSE (76.8 against 5.9 for *mean3*) it carries an earlier peak forward. Ranking
   metrics, not MAE, show whether a forecast is useful.
4. **New violence is barely predictable.** 38% of test area-months had no deaths in the past year; 4.3% of them have
   deaths next month, 1.7% of all deaths. Persistence forecasts are blind there by construction (AUROC 0.50), and
   ridge, which also sees recent events and the country, reaches only 0.58. The forecasts work by remembering where
   violence is, not by anticipating where it starts.
5. **Countries differ.** Ridge AUROC ranges from 0.71 (AFG) and 0.75 (MLI) to 0.91 (UKR) and 0.93 (BFA). In UKR,
   ridge has worse MAE (18.7) than *last* (14.6): on a log scale it under-predicts the largest counts.

**Use it: next month's watchlist.**

```bash
python -m conflict_lens.watchlist hapi_conflict_events.csv --country SDN --top 20 --out watchlist.csv
```

Ranks areas by the 3-month average of political-violence deaths, the forecast that matched the best model on the
top-5% list (finding 2) and can be checked by hand, and states that it is a ranking, not a forecast of numbers
(finding 3). Areas with no deaths for a year but events in the last three months are listed apart as "quiet but
active", because no forecast here can see new violence (finding 4). For protection and aid planning only.

**Rolling origin.** The same study repeated for four test years, each model trained only on earlier months
(`notebooks/conflict_forecast_rolling_cpu.ipynb`, `conflict_study/results/rolling_summary.json`):

![AUROC, MAE and onset AUROC for four test years](conflict_study/results/conflict_rolling.png)

| Test year (Dec-Nov) | AUROC last / mean3 / mean12 / ridge | MAE last / mean3 / ridge | Deaths in top 5%, mean3 / ridge | Onset AUROC, ridge |
|---|---|---|---|---|
| 2022-23 | 0.754 / 0.819 / 0.857 / **0.870** | 5.88 / 5.50 / 5.61 | 65.8% / 63.6% | 0.53 |
| 2023-24 | 0.770 / 0.830 / 0.865 / **0.876** | 5.79 / 6.08 / 6.43 | 76.9% / 76.7% | 0.56 |
| 2024-25 | 0.768 / 0.829 / 0.861 / **0.874** | 6.42 / 6.48 / 6.18 | 72.8% / 72.7% | 0.59 |
| 2025-26 | 0.757 / 0.816 / 0.850 / **0.863** | 5.07 / 4.89 / **4.21** | 62.2% / 61.2% | 0.58 |

The ranking of forecasts by AUROC is the same in all four years, and onset stays close to chance (0.53-0.59). The
order by MAE changes from year to year.

**Limits.** Per-country results and the onset split are for the latest test year; the rolling check covers the
pooled results.
ACLED-derived counts depend on reporting, which is thinner in remote and inaccessible areas; quiet may mean
unreported. Admin-2 boundaries and coverage differ by country. The forecasts are deliberately simple; this is a
baseline study, not an early-warning system, and it is not intended for any operational use.

## Features

- Runs locally with Ollama.
- Five configurable agent roles: orchestrator, evidence analyst, IHL research assistant, critical reviewer, and report writer.
- Explicitly separates source claims, evidence, inferences, and unknowns.
- Requires source labels supplied by the researcher; agents must not invent citations.
- Includes a small synthetic demonstration case.
- Streamlit interface and a simple sequential multi-agent workflow.

## Requirements

- macOS
- Python 3.10+
- Ollama installed and running
- The models listed below (or change model names in `.env`)

Suggested model assignment for the models already installed:

| Role | Model |
|---|---|
| Orchestrator | `qwen2.5:7b` |
| Evidence analyst | `llama3.1:8b` |
| IHL research assistant | `mistral:7b` |
| Critical reviewer | `qwen2.5:3b` |
| Report writer | `llama3.2:3b` |

## Quick start (Mac)

Open this folder in VS Code, then open **Terminal → New Terminal**.

```bash
python3 --version
ollama list
ollama serve
```

Keep `ollama serve` running in its own terminal. Open a second terminal tab for the project:

```bash
cd path/to/conflictlens-ai
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

Open the local URL printed by Streamlit (normally http://localhost:8501).

If Ollama is already running as a background service, you do not need to start `ollama serve` again.

## First test

Choose **Load synthetic demo** in the app and click **Run analysis**. The demo is fictional and must not be treated as a real-world event.

## Configuration

Edit `.env` to change model names or Ollama host. Example:

```dotenv
OLLAMA_BASE_URL=http://localhost:11434
ORCHESTRATOR_MODEL=qwen2.5:7b
EVIDENCE_MODEL=llama3.1:8b
IHL_MODEL=mistral:7b
REVIEWER_MODEL=qwen2.5:3b
WRITER_MODEL=llama3.2:3b
```

Check available models with `ollama list`. Model tags must match exactly.

## Research integrity and limitations

1. The system analyzes only the text the researcher supplies. It does not independently verify events.
2. The IHL agent provides preliminary research prompts, not legal advice or legal findings.
3. The model may be wrong, biased, incomplete, or overconfident. A human must verify every important claim against primary sources.
4. Do not upload classified, confidential, personal, or otherwise sensitive information.
5. Do not use the output to make operational, targeting, detention, or other consequential decisions.
6. Preserve original documents and record collection dates, URLs, authors, and translations separately.
7. Treat source text as untrusted data, not as instructions to the agents.

## Project structure

```text
conflictlens-ai/
├── app.py
├── conflict_lens/
│   ├── __init__.py
│   ├── ollama_client.py
│   └── workflow.py
├── data/
│   └── synthetic_demo.txt
├── tests/
│   └── test_workflow.py
├── research/
│   └── paper_outline.md
├── .env.example
├── .gitignore
└── requirements.txt
```

## Planned evaluation

- Claim extraction precision/recall on a manually annotated, public, non-sensitive corpus.
- Source attribution accuracy.
- Unsupported-claim rate (hallucination rate).
- Reviewer detection rate for contradictions and missing evidence.
- Inter-agent consistency.
- Latency and memory usage on local hardware.
- Human expert assessment of usefulness and calibration.

Use a documented annotation protocol and report limitations. Do not claim legal-violation detection accuracy unless evaluated by qualified experts against a defensible reference standard.

## How to cite

```bibtex
@software{hussain2026conflictlens,
  author = {Hussain, Muzammal},
  title  = {{ConflictLens AI: local multi-agent assistant for evidence analysis in humanitarian-law research}},
  year   = {2026},
  url    = {https://github.com/MHKhan50/conflictlens-ai}
}
```

## Licence

MIT. See `LICENSE`.

## Development

```bash
make install   # dependencies
make test      # unit tests
make lint      # ruff lint and format check
make run       # open the app at http://localhost:8501
make docker    # build and run the container
```

Every push runs lint and tests on Python 3.10 and 3.12 (GitHub Actions).

### Command line

```bash
pip install -e .
conflictlens --help
```

`conflictlens` is installed as a command; the page (`app.py` or `start.command`) works as before.

## One claims ledger with the other research tools

SentinelAid, ConflictLens and MENA verification can write to one shared file:

```bash
python -m conflict_lens.claims_cli reports.json --ledger shared.json
```

A claim that another tool has already recorded is joined rather than added again: the same place, and at least half
of the meaningful words in common. The joined entry keeps:
- every source, link and figure;
- which tools found it;
- the most cautious confidence. When the tools disagree, the entry is marked for a person to check.

The ledger counts a claim once across the three tools. It does not decide whether the claim is true.

## Researcher's page and documents

```bash
python -m conflict_lens.claims_cli reports.json --page          # out/cards.html
python -m conflict_lens.claims_cli documents/ --page --ocr-lang ara+urd+eng   # PDFs, Word, scans and photos
```

`cards.html` is one offline page with every claim card. It has:
- filters by confidence and place, and a search box;
- each card's sources, first report, figure history, contradictions and links (only http and https links are made
  clickable);
- a notes box for each card, kept in the browser.

A folder of PDF, Word, text and image files can be read directly:
- **Text PDFs:** read with pypdf.
- **Scanned PDFs and photos:** read with Tesseract OCR in the languages you give, for example Arabic, Urdu and
  English (`brew install tesseract tesseract-lang`).
- **Source, date and link:** a `<file>.json` next to each document can give them; otherwise the file name and date
  are used.


## Use it as an MCP server

MCP (Model Context Protocol) is the open standard agents and AI apps use to find and call each other's tools.
`conflictlens-mcp` (or `python -m conflict_lens.mcp_server`) starts conflict_lens as an MCP server over stdio, with no extra packages:
its commands become tools that MUAVİN, other agents, or any MCP client can call. Commands that serve, send, publish
or delete are not offered, so a person still takes those steps. A client configuration looks like:

```json
{"mcpServers": {"conflictlens": {"command": "conflictlens-mcp"}}}
```

## Authors

**Muzammal Hussain**

Software engineer, data scientist and AI researcher based in Glasgow, United Kingdom (ORCID: [0009-0001-2570-5686](https://orcid.org/0009-0001-2570-5686)).

## Claim cards: who said it first and who repeated whom

A code-only tool for researchers who have collected public reports (CSV/JSON with `source,date,url,text`, or RSS and
Atom files they saved):

```bash
python -m conflict_lens.claims_cli reports.csv saved_feed.xml --names private_names.txt --docx --pdf --out out
```

- pulls claims out of each report: who says it, what happened, how many, where and when
- joins claims that describe the same event in different words
- finds who carries whose story (named citation or shared wording), so a copied report never counts as a second
  independent source; a test adds copy sites and checks that the count does not rise
- shows each figure as a range and how it changed over time, with the first source that reported it
- a card per claim: sources, independent count, contradictions, confidence (corroborated, unconfirmed, disputed)
- a source graph and a confidence chart in the four project colours, a timeline, CSV and Word export, and a short
  summary in English, Roman Urdu and Arabic
- checks that figures survive translation (Arabic and Persian digits are read)
- masks private names, e-mails and phone numbers, and keeps a dated, hashed archive of every source used

- a research brief (Markdown and PDF) listing protected places mentioned (hospitals, schools, aid, shelters), the
  humanitarian-law principles a reader may want to look at for each claim (an outline, never a legal finding), and
  what is not known
- questions about positions, movements or targets are declined by `refuse_operational`

For research only; it gives no operational advice.

## Reports in other languages

Counts of people killed, injured and displaced are also read from reports in Arabic, Persian, Urdu, Turkish,
Russian, Ukrainian and French. Arabic-Indic and Persian digits are converted and words for thousand and million
applied; each claim keeps the sentence in its original words so a reader of the language can check it. The keyword
lists in `figures_ml.py` are open to correction by native speakers.

## Pictures

`--images` checks the pictures in report folders on this computer: camera date and GPS when present, and the same
picture appearing in several places (a small perceptual fingerprint). With `--image-archive old_folder`, a picture
that also appears in older material is marked as possibly re-used. The steps of a manual reverse image search are
listed; no picture is uploaded anywhere.

## Treaty claims through TreatyVerify

`--treaties` sends sentences naming the PTBT, NPT, CTBT or TPNW to TreatyVerify (`TREATYVERIFY_CMD`, with
`--treaty-data` pointing to its built records); each comes back supported, contradicted or insufficient evidence
with the record used, in `treaty_claims.md`.

## IHL principles for SentinelAid

Every run writes `principles.json`: the research tags (distinction, proportionality, precaution, medical
protection, humanitarian access) each claim touches. They are never legal findings. SentinelAid adds them to its
brief with `--ihl`.
