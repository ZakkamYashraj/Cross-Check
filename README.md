# Cross-Check

**Highlight a road-accident claim on any news page and get a verdict backed by official Indian government data, with the source and caveats.**

Built for *Blind Build* (The Fable Club, VIT Chennai, 20 Dec 2026).
Brief drawn: **India road accidents** (dataset) · **Local journalist** (user) · **Browser extension** (format).

## The user
A city-beat journalist who needs a story by evening and facts that hold up. Road-safety numbers are quoted everywhere and are often wrong, rounded, or from a different source or year.

## How it works
```
highlight text -> right-click "Cross-Check this claim"
  -> extension side panel -> local FastAPI backend
       1. LLM parses the sentence into a structured claim (place, metric, year, direction, number)
          (rule-based fallback if no API key / no internet)
       2. Code looks the numbers up in the MoRTH / NCRB tables
       3. Code computes the verdict: supported / partly supported / not supported / not covered
  -> panel shows verdict, exact figures, quotable line, source, caveats
```
**The LLM never produces numbers or verdicts.** Numbers come from the tables; if the data cannot answer the claim, the tool says "not covered" instead of guessing.

## Features
- Trend claims ("deaths rose in 2019 vs 2018") and number claims ("1,252 deaths in 2019")
- States, UTs and 50+ cities incl. Chennai; Tamil Nadu series from 1993
- Cross-source warnings (MoRTH vs NCRB vs revised reports disagree)
- Honest limits: no streets/localities, no "this year", data ends 2018-2023 depending on table

## Run it (about 5 minutes)
```bash
git clone <this repo> && cd cross-check/backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example ../.env                          # optional: add ANTHROPIC_API_KEY
uvicorn app.main:app --port 8000
pytest                                              # optional
```
Load the extension: open `chrome://extensions` -> turn on **Developer mode** -> **Load unpacked** -> choose the `extension/` folder.
Then highlight a sentence on any page, right-click, **Cross-Check this claim**.

## Tech stack
Chrome extension (Manifest V3, side panel) · Python, FastAPI, pandas · Anthropic API for claim parsing (optional) · pytest

## Dataset credit and licence
Official statistics from the Ministry of Road Transport & Highways (MoRTH, *Road Accidents in India*) and the National Crime Records Bureau (NCRB, *Accidental Deaths & Suicides in India*), released under the **Government Open Data License - India (GODL-India)**. Tables were supplied by the Blind Build organisers (reshaped from public Kaggle copies); see [`data/DATASET_README.md`](data/DATASET_README.md) for the full source list and column notes. Code is MIT-licensed (see `LICENSE`).

## How the twist and format shaped the design
See [`docs/twist-and-format.md`](docs/twist-and-format.md).

## Limitations
India publishes counts, not individual crashes, so claims about specific roads, areas or recent months cannot be verified. Some years differ between sources; the tool shows both.

## Team
Zakkam Yashraj ([@ZakkamYashraj](https://github.com/ZakkamYashraj)) - solo.

## Demo
![Cross-Check checking a news paragraph](docs/demo.png)
