# JAMB DOMINANCE — data-driven prep system for UTME 2027

An unfair-but-legal exam weapon built from **6,328 real JAMB past questions (1978–2025)**,
statistics, and causal machine learning. Built for one candidate: **Maths · English · Physics ·
Chemistry**, exam window **15–25 March 2027**.

---

## What this is

| Layer | What it does | Where |
|---|---|---|
| **Question bank** | 6,369 past questions (1978–2025), topic-tagged, **2,068 with answer keys (1,858 drill-ready)**, 958 worked explanations and growing, 55 passages attached, 212 context-broken quarantined | `data/question_bank.json` |
| **Statistics** | Topic-frequency (the high-yield map), option-letter priors, repeat-pattern detection | `src/analysis.py` → `reports/analysis_report.md` |
| **Causal ML** | X-learner estimates which topic-hours *cause* score gains → weekly time allocation | `src/causal_roi.py` → `reports/causal_roi_report.md` |
| **Teaching layer** | Condensed notes for Maths, Physics, Chemistry, English + Wounds to Wings (2027 novel) guide | `data/teach/` |
| **Drill app v3** | Smart drill with worked explanations + timing after every answer, SRS per-question scheduling ("Due" deck), error re-drill, disputed-key workflow, exam-fidelity mock (palette/flags/120-min timer/on-screen calculator, scored /400), Rasch ability predictor, Learn tab, progress export/import | `app/` → `uvicorn app.main:app --host 0.0.0.0 --port 8000` |
| **Offline phone app** | ONE self-contained HTML file — whole system on any phone with zero internet, localStorage progress + export/import for device migration | `dist/jamb-dominance-offline.html` (`python3 src/export_offline.py`) |
| **Battle plan** | 13-week schedule to 15 March 2027 incl. logistics and exam tactics | `reports/study_plan.md` |

## Run it

```bash
cd jamb-dominance
pip install fastapi uvicorn scikit-learn pdfplumber   # once
python3 src/build_bank.py      # rebuild the bank from data/raw sources
python3 src/analysis.py        # frequency / option-bias / repeat analysis
python3 src/causal_roi.py      # causal ROI leaderboard (add --real to refit on app attempts)
python3 src/export_offline.py  # build dist/jamb-dominance-offline.html (single-file offline app)
uvicorn app.main:app --host 0.0.0.0 --port 8000      # the drill app (v2)
```

Open http://localhost:8000 — mobile-first. The app has four tabs:
**Dashboard** (score predictor, ROI topics, option bias) · **Drill** (smart decks with explanations after every answer + "Review my mistakes" error re-drill) · **Mock** (exam-fidelity: English 60 + MTH/PHY/CHE 40, 120-min auto-submitting timer, section palette, per-question flagging, scored /400) · **Learn** (condensed teaching notes for all 4 subjects + Wounds to Wings novel guide).

**True offline phone mode:** `python3 src/export_offline.py` writes `dist/jamb-dominance-offline.html` — ONE file containing all drill-ready keyed questions with explanations + all notes. Send it to any phone (WhatsApp/email/Drive), open in any browser: full drills, mock, and review work with **zero internet**; progress persists in that device's localStorage.

## The honest methodology

- **"Little knowledge → high score"** is delivered by compression, not magic: ~40% of topics
  produce ~80% of questions; the plan teaches those first. Pure guessing scores 25%; the system
  adds retention (spaced repetition), allocation efficiency (causal ROI), and legal point
  recovery (elimination + answer-letter priors on 2,068 keyed questions: A 25.9% / B 24.9% /
  C 25.5% / D 23.6%).
- **Causal model:** X-learner (GBM base) over a simulated student-week panel calibrated to the
  bank's topic frequencies. The drill app logs every attempt to `data/attempts.db`;
  `python3 src/causal_roi.py --real` refits on her actual data.
- **No exam malpractice:** everything runs before exam day. Nothing here feeds answers during
  the live CBT.
- **Answer keys:** 1,473 questions carry keys — 1,118 from verified source grids (2010–2018 paper
  compilations with official ANSWERS grids, StudentFirst 2015 papers, jamb-bot) plus **240 solved
  by the assistant** (`answer_source: ai_solved`) with worked explanations. Questions without keys
  are kept in the bank for study/frequency analysis but not served in scored drills. The annotation
  layer lives in `data/annotations.json` (`src/apply_extras.py`, `src/fix_annotations.py`) and is
  re-applied on every rebuild.

## Data sources & credits

| Source | Coverage | Notes |
|---|---|---|
| `lahan-xyz/jamb-past-questions` (GitHub) | ~8,100 Qs, 1978–2025, 4 subjects | Clean structured scrape of myschool.ng classroom; no answer keys |
| `Mrunicornspeaks/JAMB-Question-Bank` (GitHub) | 1,000 Use of English records | Topic-labelled draft extraction; credit **LarnEDU**; non-commercial use only |
| `Chieze-Franklin/jamb-bot` (GitHub) | 58 modern Qs with verified answers | Small sample set |
| MySchoolGist past-question PDFs | 1983–2004 paper scans | Backup archive |
| SuccessTonics PDFs (2010–2018) | ~950 Qs with ANSWER KEYS | Key source |
| StudentFirst 2015 papers (media.studentfirst.ng) | ~190 Qs with answer keys | Key source; 2027 novel intel (*Wounds to Wings*) |

All content is used for personal, non-commercial study. Past questions remain the property of
JAMB / their compilers.

## Repo layout

```
jamb-dominance/
├── data/
│   ├── raw/                  # original downloads (PDFs, JS dumps, JSON)
│   ├── teach/                # teaching notes: 4 subjects + Wounds to Wings guide
│   ├── solutions/            # AI-solved key batches + pending question sets
│   ├── question_bank.json    # the unified bank
│   ├── annotations.json      # durable AI keys/explanations (re-applied on rebuild)
│   ├── analysis.json         # topic frequencies, option bias, repeats
│   ├── causal_roi.json       # ROI leaderboard + weekly allocation
│   └── attempts.db           # her attempt log (created on first use)
├── src/                      # build_bank · apply_extras · fix_annotations · analysis · causal_roi · export_offline
├── app/                      # FastAPI + single-file SPA (Dashboard/Drill/Mock/Learn)
├── dist/                     # jamb-dominance-offline.html (single-file phone app)
└── reports/                  # analysis · causal ROI · study plan
```
