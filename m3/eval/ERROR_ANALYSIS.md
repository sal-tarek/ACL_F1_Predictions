# Error analysis: question-answering test set

Source: `eval/qa_test_set.json` (40 conversations) run through the app's own pipeline by
`eval/qa_runner.py`. Each failing item is counted once, at the **first** stage that went wrong
(brief, section 6). Gold rows are the expected template's rows at run time.

Run on 5 Dec 2026: NLU = Member 1's rules + name replacing, retrieval = Neo4j, LLM = stub.
The two LLM stages (the model misread the rows, hallucination) are added when Member 3's
models are in the app (`python eval/qa_runner.py --models ...`).

## Result

| Run | Passed | Intent | Entity | Query |
|---|---|---|---|---|
| Before the season fix (`--no-narrow`, `qa_before_narrowing.json`) | 31/40 | 4 | 5 | 0 |
| After the season fix (`qa_last_run.json`) | **35/40** | 4 | 1 | 0 |

By category after the fix: plain 15/18, follow-ups 4/5, ambiguous 6/7, out of scope 4/4,
empty results 4/4, predictions 2/2.

## Failures by stage, with examples

### Intent (4)
| Item | Message | What happened | Cause |
|---|---|---|---|
| cp1 | Who were Mercedes' drivers in 2016? | "please rephrase" | no rule for a team's line-up ("drivers" + team) |
| sh2 | Which drivers switched teams between 2018 and 2019? | "please rephrase" | no rule for "switched / changed teams" (the brief's own example fails the same way) |
| rc2 | Which driver has won the most races at Suzuka? | answered as `season_history`: the all-time record, Suzuka dropped | "most races" scores for season_history; the named circuit is ignored. Worse than a refusal: a confident wrong answer |
| fu4 | (after a profile question) How many podiums did he get in 2018? | kept `driver_profile`, season dropped | "podium" ties across three intents, so the classifier is unsure and the follow-up rule keeps the cached intent |

### Entity (1 left; 5 before the fix)
| Item | Message | What happened | Cause |
|---|---|---|---|
| am4 | How many points did Hill score in 1996? | "please rephrase" | "hill" is on the skip list of common English words, so the surname is never looked up |
| rc1, am3, am6, am7 | 2008 Brazilian GP; Rosberg 1982; Schumacher 2001; Hamilton or Rosberg 2016 | **fixed**: asked which one, although the year already settles (or narrows) it | the extractor returns every name that matches; nothing used the year |

### Query (0)
Every item that reached retrieval with the right intent and slots ran the expected template and
returned the gold rows.

## One real problem and its fix (for "Improvements")

**Problem.** Surnames and renamed races are ambiguous: "Rosberg" is Keke or Nico; the alias
"Brazilian Grand Prix" points to both the Brazilian and the São Paulo Grand Prix. The assistant
asked the user to choose even when the message's year already decided it ("Rosberg in 1982":
only Keke raced then), and offered impossible options ("Schumacher in 2001" listed Mick).

**Fix.** `retrieval/narrow.py`: before asking back, the graph keeps only the candidates that
took part in a race in the message's season or years (drivers and teams with a result, races
held, circuits used). One left: resolved without a question. Several: the question lists only
those. None, or no year in the message: unchanged, so nothing is guessed.

**Effect.** 31/40 → 35/40 on the same items; entity failures 5 → 1. Tests: `tests/test_narrow.py`.

## Remaining NLU issues (Member 1)
cp1, sh2, rc2, fu4 (intent rules) and am4 (skip list). Suggested fixes are in the team chat.
