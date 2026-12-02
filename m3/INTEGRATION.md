# Milestone 3 app: session state and integration (Member 4, Samuel)

Branch `m3-integration`, made from `intents`. The Streamlit app lives in `m3/`, next to
Member 1's files, so it imports her modules directly (`names`, `preprocess`, `classify_rules`).

## Run

From inside `m3/`:

```bash
pip install -r requirements.txt
python -m nltk.downloader wordnet      # once, for Salma's lemmatizer
streamlit run app.py
pytest -q                               # 33 tests
```

The app needs the CSVs in `../data` (git-ignored, same as Milestone 1/2) for Member 1's name
lists. Without them it falls back to the stub classifier. The sidebar shows which one is live
(`Intent + entities: member1 (rules+replace)` or `stub`).

| Env var | Values | Default |
|---|---|---|
| `F1_NLU` | `auto`, `member1`, `stub` | `auto` (member1 if `../data` exists) |
| `F1_CLASSIFIER` | `rules`, `embed` | `rules` (rules+replace was best in Salma's runs) |
| `F1_LOG_PATH` | path | `m3/logs/turns.jsonl` |

## Status of each part

| Part | Status | Where |
|---|---|---|
| Member 1: intent | **Live**: `mentions_f1` → `replace_names` → `classify_rules` | `pipeline/member1_bridge.py` |
| Member 1: entities | **Interim** adapter on `replace_names()` output, until Salma's Part B | `pipeline/member1_bridge.py` |
| Member 2: templates | Stub (fake rows; relationship names are guesses) | `stubs/stub_retrieval.py` |
| Member 2: prediction, `FEATURE_SPEC` | Stub / placeholder features | `stubs/stub_predict.py`, `pipeline/features.py` |
| Member 3: LLM, `MODELS` | Stub (`stub/always-fails` demos the error path) | `stubs/stub_llm.py`, `config.py` |

To plug a part in, edit only `pipeline/adapters.py` (one import each).

## Layout (my files)

| Path | What it does |
|---|---|
| `app.py` | Streamlit: chat view, prediction view, sidebar with the entity cache |
| `pipeline/integration.py` | `handle_message()`: the whole question flow |
| `pipeline/session.py` | Entity cache, merge rules, follow-up detection, pending clarification, per-session lock |
| `pipeline/intents.py` | The 11 intents from `INTENTS.md`, with required slots |
| `pipeline/contracts.py` | Data types every part exchanges |
| `pipeline/adapters.py` | One place to swap stubs for real modules |
| `pipeline/member1_bridge.py` | Salma's code → contracts |
| `pipeline/logger.py` | One JSONL record per turn (and per model) |
| `pipeline/trace_view.py` | Subgraph → static drawing, node table, edge table, relationship statements |
| `ui/theme.py` | F1 look: CSS, banner, entity chips, cache cards, lights-out loader, podium reveal, team colours |
| `ui/charts.py` | Probability gauge, local SHAP bars (Plotly), interactive subgraph (bundled vis-network, works offline) |
| `ui/vendor/vis-network.min.js` | vis-network 9.1.2 (MIT/Apache-2.0), bundled so no extra package is needed |
| `.streamlit/config.toml` | Dark carbon / racing-red theme |
| `pipeline/features.py`, `pipeline/prediction.py` | Manual input spec, validation, the prediction path |
| `tests/` | Integration tests (stubs) and Member 1 bridge tests (fixture CSVs) |

## How a message flows

1. **Pending clarification?** Read the message as the answer (a name, an option number, the missing
   slot). If it isn't one, handle it as a new question.
2. **Intent.** If the classifier is confident, use its intent. If it's unsure and the message is a
   follow-up ("And in 2020?", "What about Norris?", "he", "2021?"), keep the cached intent.
   `out_of_scope` gives a refusal with no trace, and the cache is untouched. Otherwise ask the user
   to rephrase.
3. **Merge with the cache.** Named slots replace only themselves. Groups are replaced whole: time
   (season *or* year range) and place (race *or* circuit). Ambiguous slots never come from the cache.
4. **Ambiguous name** ("Hamilton" → Lewis or Duncan) or **missing slot** ("Which year?" for a race
   without a year): ask, and remember the question.
5. **Commit** to the cache. A podium intent opens the prediction view pre-filled.
6. **Template**, with only the slots that intent uses. 0 rows: "no data", and the LLM isn't called.
7. **LLM**, once for each of the 2 chosen models. On failure: "API connection error" plus a direct
   reading of the rows.
8. **Log** every outcome.

## Problems found and fixed (for the report's "Improvements")

- **Stale place in the cache.** "Silverstone" from an earlier question was sent along with a new
  "German Grand Prix" question. Fix: race and circuit form one slot group, so naming one drops the
  other. Found by the end-to-end test with Member 1's real extractor.
- **Messages processed out of order.** A message sent while the previous one was still running
  (Streamlit starts a new script run) got its reply out of order and missed the pending
  clarification. Fix: a per-session lock, so turns run one at a time.
- **Ambiguous name reused from the cache.** "Schumacher" after a Hamilton question could silently
  keep Hamilton. Fix: an ambiguous slot is removed before merging, and the app asks.

## Open points for the team

- **"Hamilton" always asks** (Lewis or Duncan), because Salma's name lists include both, and so does
  "Verstappen" (Max or Jos). Brief-safe, but it slows the demo. The alternative is preferring the
  driver with far more races and saying so (see `NOTES_FOR_DISCUSSION.md`).
- Salma: the `extract_entities()` return format is in `pipeline/contracts.py` (`Extraction`), and
  the bridge already produces it, so her Part B can replace it with the same output.
- Daniel: `FEATURE_SPEC` (9 M1 features), the node/edge format for graph-shaped results.
- Layla: real `MODELS` ids, and `answer()` raising on API errors.

## Demo tips

- **Fast demo mode** (sidebar) turns off the animations for a quick live run.
- The example buttons on the empty chat run the key scenarios in one click.
- Toasts show each cache change ("Cache: season → 2016"); the sidebar cards flash the changed slot.
