# Milestone 3: intents and member 1 decisions

This file tracks what we decide for intent classification and entity extraction.
The intent list (the "question types") is member 2's part in the brief, so share it with them.

## Brief rules for the intent list

- At least 10 intents: the brief's 7 rows, plus out of scope, plus podium prediction, plus one of our own.
- An intent is a family of questions, not one sentence.
- Each intent has 4 different questions, not 4 rewordings of the same question.
- At least 6 of the 10 are new compared to the 5 M2 queries.
- At least 3 cross two or more hops, and at least 2 take more than one entity.

## Intents

### 1. `driver_performance` (agreed)

How one driver did, over a season, a career, or at a circuit.

| # | Question | Kind |
| --- | --- | --- |
| 1 | How many points and wins did Hamilton get in 2020? | season |
| 2 | How many career podiums does Leclerc have? | career |
| 3 | What's Verstappen's average finish at Monza? | at a circuit |
| 4 | How many wins did Alonso have at Silverstone before 2015? | circuit plus year range |

Entities: driver, plus optionally a year, a year range or a circuit.

### 2. `constructor_performance` (agreed)

How one team did, over a season, a period or its history.

| # | Question | Kind |
| --- | --- | --- |
| 1 | How many points did Ferrari score in 2022? | season points |
| 2 | How reliable was Williams between 2014 and 2021? | reliability over a period |
| 3 | How many wins has McLaren had in its history? | career wins |
| 4 | How many podiums did Red Bull get at Silverstone? | at a circuit |

Entities: constructor, plus optionally a year, a year range or a circuit.

Question 2 is the same as M2 query 2, so this intent is not "new" on that question alone.

### 3. `head_to_head` (agreed)

Comparing two drivers in the races they both drove.

| # | Question | Kind |
| --- | --- | --- |
| 1 | Who finished ahead more often, Norris or Ricciardo at McLaren? | teammates, race finishes |
| 2 | Who out-qualified whom more often in 2022, Leclerc or Sainz? | teammates, qualifying |
| 3 | Who scored more points in 2021, Hamilton or Verstappen? | rivals, season points |
| 4 | Who got more podiums when Alonso and Hamilton were teammates at McLaren? | teammates, podiums |

Entities: two drivers, plus optionally a team or a year. Counts toward "at least 2 intents take more than one entity".

Question 1 is the same kind as M2 query 3 (Hamilton vs Bottas). The other three are new.

### 4. `race_circuit_facts` (agreed)

Facts about one race or one circuit.

| # | Question | Kind |
| --- | --- | --- |
| 1 | Who won the 2019 German Grand Prix? | race winner |
| 2 | Who was on the podium at the 2021 Abu Dhabi Grand Prix? | race podium |
| 3 | How many Grand Prix races have been held at Monza? | races at a circuit |
| 4 | Which country and city is Suzuka in? | circuit location |

Entities: a race (Grand Prix name plus year) or a circuit.

- A race needs both the name and the year. A missing year is an ask-back case ("Which year?").
- A Grand Prix name is a race name, not a circuit. The German Grand Prix was held at Hockenheim in some years and the Nürburgring in others. In the graph the race is a `Race` node (name, year) and the track is a separate `Circuit` node.

### 5. `qualifying_grid` (agreed)

Qualifying results and starting positions.

| # | Question | Kind |
| --- | --- | --- |
| 1 | How many pole positions did Hamilton get in 2019? | poles |
| 2 | Who started on pole at the 2021 British Grand Prix? | pole for one race |
| 3 | Which driver gained the most places from the grid at Monza in 2021? | start vs finish |
| 4 | How many times did Norris reach Q3 in 2023? | Q3 appearances |

Entities: a driver and a year, or a race.

- Qualifying data starts in 1994. Earlier years return no rows ("no data in the graph").
- "Places gained" = `grid` minus `position` on the `Result` node (start 10th, finish 3rd = 7 places).

### 6. `pit_stops` (agreed)

Pit stops in a race, or for one driver.

| # | Question | Kind |
| --- | --- | --- |
| 1 | What was the fastest pit stop at the 2023 Qatar Grand Prix? | fastest in a race |
| 2 | How many pit stops did Hamilton make at the 2021 British Grand Prix? | one driver, one race |
| 3 | What was the average number of stops per driver at the 2022 Monaco Grand Prix? | average in a race |
| 4 | Which driver had the fastest average pit stop in 2022? | season |

Entities: a race, or a driver plus a race, or a year.

- Pit stop data starts in 2011. Earlier years return no rows.
- `PitStop` links to the driver and the race only, not the team, so team pit stop questions are left out.

### 7. `season_history` (agreed)

Facts about a whole season, not one driver or one team.

| # | Question | Kind |
| --- | --- | --- |
| 1 | Who had the most points in the 2016 season? | points leader |
| 2 | How many drivers raced in the 2005 season? | drivers per season |
| 3 | How many races were in the 2024 season? | races per season |
| 4 | Which team won the most races in the 2010 season? | top team of a season |

Entities: a year.

- All four questions are new compared to M2. Team changes between seasons (M2 query 5) was swapped out so this intent counts as new.
- There is no standings table in the graph. "Most points" adds up race results, without sprints, so recent totals may differ slightly from the official championship.

### 8. `retirements` (agreed, our own extra intent)

Who did not finish races (retired, DNF), and why.

| # | Question | Kind |
| --- | --- | --- |
| 1 | How many times did Hamilton retire from a race in 2016? | one driver's retirements |
| 2 | What was the most common reason for retiring in 2010? | top reason in a season |
| 3 | How many cars finished the 2011 Canadian Grand Prix? | finishers in one race |
| 4 | How many engine failures did Ferrari have in 2006? | one team, one reason |

Entities: a driver, a team or a race, plus a year. Question 4 takes two entities (team and year).

- Uses the `Status` node, which no other intent uses.
- Differs from intent 2: reliability there is one percentage, this intent is about the reasons and counts.

### 9. `out_of_scope` (agreed)

Questions the assistant cannot answer. Reply "I don't have the knowledge to answer that", with no Cypher template and no retrieval trace.

| # | Question | Kind |
| --- | --- | --- |
| 1 | What's the weather in Cairo today? | not about F1 |
| 2 | Who won the 2023 Champions League? | other sport |
| 3 | What tyres did Verstappen use at the 2021 Monaco Grand Prix? | F1, no tyre data in the graph |
| 4 | How much does Hamilton earn per year? | F1, no salary data in the graph |

Entities: none.

- Brief rule: with embeddings, a low similarity score alone cannot mark a message out of scope (a low score means "please rephrase"). Out of scope needs another check, for example non-F1 words, or no F1 entity in the message.

### 10. `podium_prediction` (agreed)

The user wants the M1 model to predict a top 3 finish. No Cypher template: the message opens the prediction view with the form pre-filled.

| # | Question | Kind |
| --- | --- | --- |
| 1 | Predict Norris at the 2024 Miami Grand Prix. | the brief's example |
| 2 | Will Leclerc get a podium at the 2024 Monaco Grand Prix if he starts on pole? | plus a grid position |
| 3 | What are Hamilton's chances of a top 3 at the 2023 British Grand Prix? | worded as "chances" |
| 4 | Can Sainz finish on the podium in Singapore 2023 starting 5th? | race by city, plus a grid position |

Entities: a driver and a race, plus any pre-race values the user gives (for example "starts 5th"). Missing values get a default shown in grey.

- Which values can be pre-filled depends on the M1 model's features. Check the list with member 2.
- Differs from intent 1: "predict", "will", "chances", "can… finish" point to the future, intent 1 asks about the past.

### 11. `driver_profile` (agreed, extra intent for safety)

Facts about a driver as a person, not their results.

| # | Question | Kind |
| --- | --- | --- |
| 1 | What nationality is Charles Leclerc? | nationality |
| 2 | When was Fernando Alonso born? | date of birth |
| 3 | Which teams has Sebastian Vettel driven for? | career teams (Driver, Result, Constructor) |
| 4 | What is Lando Norris's car number and driver code? | number and code |

Entities: a driver.

- Added so the "at least 6 new" rule holds. None of the M2 queries are like this.
- Car numbers exist only from 2014 (and codes only for some drivers), so older drivers return no data for question 4.

## Check against the Section 2a requirements

| Requirement | Status |
| --- | --- |
| At least 10 intents | Yes, 11 |
| At least one per row of the brief's table (7 rows) | Yes, intents 1 to 7 |
| At least 3 cross 2 or more hops | Yes, for example intent 1 at a circuit (Driver, Result, Race, Circuit), intent 4 race podium, intent 8 (Result to Status plus Race) |
| At least 2 take more than one entity | Yes, intent 3 (two drivers), intent 1 Q4, intent 8 Q4 |
| Out-of-scope intent | Yes, intent 9 |
| Podium prediction intent | Yes, intent 10 |
| 4 different questions per intent | Yes |
| At least 6 new compared to the 5 M2 queries | Yes. Intents 1, 2 and 3 overlap with M2. New are 4, 5, 6, 7, 8 and 11 (6), or 8 when out of scope and prediction count. |

## Member 1 responsibilities (from the brief)

- Intent unsure: ask the user to rephrase.
- Entity missing or matching several (for example "Schumacher", "Lotus"): ask back.
- A follow-up with no new intent keeps the cached intent.
- The entity cache replaces only the slot the new message names. An out-of-scope message does not clear it.

## Decisions and notes

- "At a circuit" means every race held there, across all seasons. Adding a year narrows it to that race.
- The intent only says which family a question belongs to. Whether the user asked for points, wins or podiums is handled by the template, not the intent.
- Points come from Grand Prix results only, because sprints are not in the graph.
- Expected classifier behaviour: rules work when the usual keywords appear, embeddings handle rewordings better. Driver vs constructor questions ("points for Mercedes") may be confused, and entity type helps separate them.
- Team names that match several constructors (for example "Lotus" matches Lotus-Climax, Lotus-Ford, Team Lotus and others) are an ask-back case, like "Schumacher" for drivers. Each is a separate constructor in the graph.

## Classifier comparison plan

- Nothing is trained. The embedding model is pre-trained; set 1 examples are embedded once and a message goes to the nearest one by cosine similarity.
- Embeddings may confuse driver and team questions ("How did Norris do" vs "How did Mercedes do"). Fix to try: replace names with their type before classifying ("How did [DRIVER] do in [YEAR]?").
- Name lists (drivers, teams, circuits, Grand Prix names) are loaded once at start-up, not queried per message. Entity extraction uses the same lists.
- Order per message: find and replace names, classify the intent, then check that intent's required entities.
- **4 variants on the same test set:** rules without replacing, rules with replacing, embeddings without, embeddings with. Each gets accuracy and a confusion matrix. Report the replacement as a design choice, and use the with/without result as an "improvement" example.
- Tune on separate trial questions, never on set 2.

## Code (member 1)

Run from inside `m3/` with `../.venv/bin/python <file>`.

| File | What it does |
| --- | --- |
| `set1_examples.md` | Set 1: 10 example phrasings per intent (110) |
| `examples.py` | Reads set 1 into intent -> list of questions |
| `names.py` | Name lists from the CSVs (drivers, teams, circuits, Grand Prix names) plus aliases |
| `preprocess.py` | `replace_names()`: the switchable name replacing step |
| `classify_rules.py` | Rule-based classifier, empty until the rules are written |
| `classify_embed.py` | Embedding classifier: `all-MiniLM-L6-v2` (384 dimensions), cosine similarity, minimum score 0.40, margin 0.03 |
| `trial.py` | Prints each classifier's guess, with and without name replacing |
| `trial_questions.txt` | 22 labelled trial questions (validation set), 2 per intent |
| `run_trial.py` | Runs the 4 variants on a labelled file, prints every guess and the totals |
| `confusion.py` | Accuracy and confusion matrix per variant; `--plot` saves heatmaps to `figures/` |
| `check_set1.py` | Sanity check of the rules on set 1 (not a real score) |

## Plan

**Part A, intent classification (now):**
1. Go over set 1 together.
2. Write the rule-based classifier from set 1.
3. Write ~20 trial questions (the validation set: new sentences, not in set 1).
4. Experiment with all 4 variants and improve. Tune only on the trial questions.
5. Set 2 (50+ labelled questions) for the final accuracy and confusion matrices.

**Part B, entity extraction and the cache (after A):** turn found names into exact drivers, teams, circuits and races; ask back when missing or ambiguous; keep the cache for follow-ups. `replace_names()` already finds the names.

## Rule-based classifier: final version (frozen after run 7)

No more changes to the rules from here; the remaining effort goes to the embeddings.

0. **Out-of-scope check** (`preprocess.mentions_f1`): no F1 name and no F1 word -> out of scope.
1. **Clean:** lower case, accents removed.
2. **Lemmatize** (NLTK WordNet): "retiring" -> "retire", "won" -> "win". Keywords are lemmatized the same way.
3. **Keyword scores:** each intent sums the weights of its keywords in the message. 3 = strong (pit, pole, predict, nationality, title, fail to finish), 2 = medium (grid, held at, how many drivers), 1 = weak and shared (points, wins, podium).
4. **Name clues** (name replacing on): two drivers -> head-to-head +3; one driver or a team -> +1 only as a tie-breaker between driver and team performance; a named driver or team cancels the season score; a named race plus a result word -> race facts +2.
5. **Decide:** highest score wins; zero or a tie -> "unsure" (ask to rephrase).

Shared words (points, wins, podium, finish, top 3, start, grid…) carry one weight, the same in every intent that commonly uses them (`SHARED` in `classify_rules.py`), so they cancel out and the rest of the sentence decides (runs 6 and 7). Specific words are in `RULES`.

Trial result: rules 14/22 (64%; 7 unsure, 1 wrong), rules + replace 20/22 (91%; 2 unsure, 0 wrong). Optimistic, because the rules were tuned on the trial. Set 1 (220): rules 136 right / 79 unsure / 5 wrong, rules + replace 169 / 45 / 6.

Known weak spots: a question whose only clue is a shared word ends as unsure ("How often did Ferrari cars reach the chequered flag?", "How many front-row starts…?"); "championship" is not a keyword ("Who won the championship in 2010?" -> race facts); F1 questions with no data (tyres, engine oil) end as unsure, not out of scope; wordings with none of the keywords end as unsure.

## Experiment log (trial questions, 22 items)

Run with `../.venv/bin/python run_trial.py` from inside `m3/`. Each question is about 4.5%.

| # | Change | rules | rules + replace | embed | embed + replace |
| --- | --- | --- | --- | --- | --- |
| 0 | Starting point: keywords and weights (v1), embeddings min 0.40 / margin 0.03 | 36% (8 right, 8 unsure, 6 wrong) | 36% (8, 8, 6) | 32% (7, 6, 9) | 50% (11, 5, 6) |
| 1a | Rules name clues: two drivers -> head_to_head +3; one driver -> driver_performance +1; team, no driver -> constructor_performance +1 | same | 45% (10, 2, 10) | same | same |
| 1b | As 1a, but the one-driver and team clues only apply when a performance keyword is already there (tie-breaker between driver and team) | same | 45% (10, 6, 6) | same | same |
| 2 | Set 1 grown from 10 to 20 examples per intent (220), none copied from the trial questions | 36% (8, 8, 6) | 45% (10, 6, 6) | 45% (10, 4, 8) | 64% (14, 2, 6) |
| 3 | Rules: lemmatization (NLTK WordNet, verb then noun) on the message and the plain keywords | 36% (8, 7, 7) | 50% (11, 4, 7) | same | same |
| 4 | Rules: trap words and two more name clues (details below) | 64% (14, 5, 3) | 86% (19, 1, 2) | same | same |
| 5 | Out-of-scope check before every variant: no F1 name and no F1 word -> out of scope | 68% (15, 5, 2) | 91% (20, 1, 1) | 45% (10, 4, 8) | 68% (15, 2, 5) |
| 6 | Rules: "who won" given the same weight (2) in race facts and season, so the rest of the sentence decides | 73% (16, 5, 1) | 95% (21, 1, 0) | same | same |
| 7 | Rules: the run 6 idea applied to every shared word after an audit of set 1 (`SHARED` list, one weight per word) | 64% (14, 7, 1) | 91% (20, 2, 0) | same | same |

Second check on set 1 (220 questions; the 110 added in run 2 were never used to write keywords). Rules only, from run 4:

| # | rules (right, unsure, wrong) | rules + replace (right, unsure, wrong) |
| --- | --- | --- |
| 4 | 134, 65, 21 | 160, 46, 14 |
| 6 | 134, 66, 20 | 160, 46, 14 |
| 7 | 136, 79, 5 | 169, 45, 6 |

Notes on run 0:
- Name replacing already lifts embeddings from 32% to 50%. Rules do not use the placeholders yet, so replacing changes nothing for them.
- Rules mostly say "unsure" when stuck; embeddings without replacing are more often wrong (9), which is worse than asking.
- Traps that fooled all 4: "How many Grand Prix were held in 1976?" (-> race facts, "held"), "How many races did Lotus fail to finish in 1985?" (-> season). "What engine oil does Mercedes use?" fooled 3 of 4 (-> retirements, "engine").

Notes on runs 1a and 1b:
- 1a: the team and two-driver clues fixed 3 questions, but "one driver -> driver performance" pushed profile, qualifying and retirement questions with one driver into driver performance. Right went 8 -> 10, but wrong went 6 -> 10. Unsure is safer than wrong.
- 1b keeps the gain (10 right) with wrong back to 6, by using the driver/team clue only as a tie-breaker. Kept.
- Still open: "Did Hamilton win the 2019 German Grand Prix?" -> driver performance (a driver plus a race); "If Norris starts 2nd…, will he make the podium?" -> unsure ("starts" ties with "will").

Notes on run 2:
- Only embeddings change: rules do not read set 1 at run time. Embed 32% -> 45%, embed + replace 50% -> 64% (wrong 6, unsure 2).
- New wordings were checked so none copies a trial question (no "drivers' title", "held in", "fail to finish", "engine oil", "World Cup"), so the gain is not from leaking the trial set.
Notes on run 3:
- Lemmatization only for the rules. Embeddings get the text as written, because the model already handles word forms and changed text usually hurts it.
- Rules + replace: "front-row starts" now matches "start" (unsure -> right), but "What stopped Schumacher from finishing…" now matches "stop" (unsure -> pit stops, wrong). Kept on (`LEMMATIZE = True`); the "stop" clash is a trap word for the next step.
- Note: lemmatization merges "won" into "win", so keywords for both now match either form.

Notes on run 4 (each fix is general, aimed at the cause, not at one sentence):

| Mistake in run 3 | Cause | Fix |
| --- | --- | --- |
| "How many Grand Prix were held in 1976?" -> race facts | "held" pointed to race facts | "held at" (a track) -> race facts; "held in" (a year) and "how many grand prix" -> season |
| "Who won the drivers' title in 2019?" -> race facts | "title" not a keyword | added "title", "world champion" -> season (still loses to "who won", see below) |
| "How many races did Lotus fail to finish in 1985?" -> season | "fail to finish" not a keyword | "not / didn't / fail to / from finish…" -> retirements |
| "What stopped Schumacher from finishing…?" -> pit stops | "stop" | the "from finish…" keyword now outweighs "stop" |
| "What engine oil does Mercedes use?" -> retirements | "engine" on its own | dropped "engine" (engine failures are covered by "failure") |
| Gasly "date of birth", Tsunoda "nation … represent" -> unsure | missing words | "birth", "birthday", "nation", "represent" -> profile |
| "If Norris starts 2nd…, will he make the podium?" -> unsure | "will" tied with "start" | pattern "will … podium / top 3 / win" -> prediction |
| "How many races did Leclerc win in 2024?" -> unsure | "how many races" -> season | name clue: a season question names no driver or team, so the season score is cancelled when one is named |
| "Did Hamilton win the 2019 German Grand Prix?" -> driver | "win" + one driver | name clue: a named race ([race]) plus a result word -> race facts +2 |

- Caveat: these fixes came from the trial mistakes, so the trial score is now optimistic (like a validation score after tuning). Set 2 gives the real number.
- A fairer check: set 1's 110 added examples were never used to write keywords. On all 220, rules get 134 right / 65 unsure / 21 wrong, and rules + replace 160 / 46 / 14.
- Left for rules + replace: "Who won the drivers' title in 2019?" (-> race facts, "who won" 4 beats "title" 3), "Who won the 2022 World Cup?" (-> race facts, no F1 word at all), "What engine oil does Mercedes use?" (unsure, acceptable). The World Cup case needs the out-of-scope check (no F1 name and no F1 word).

Confusion matrices after run 4 (`confusion.py`, trial):
- Rules + replace: both remaining mistakes land in the race facts column ("who won" is the last strong trap word).
- Embed + replace: mistakes are spread over several columns (driver -> retirements, qualifying -> race, retirements -> team, out of scope -> season and retirements), so no single fix targets them.
- No variant gets both out-of-scope questions right, which supports a separate out-of-scope check.

Notes on run 5:
- `preprocess.mentions_f1()`: in scope if the message names a driver, team, circuit or Grand Prix, or uses an F1 word (race, driver, pole, pit, podium, champion, season, Grand Prix, qualifying…). General words like "win", "car", "fast" are left out on purpose. Switch: `F1_CHECK` in `run_trial.py`.
- This is the brief's "not by similarity alone" check, and it is separate from both classifiers.
- Fixed while checking on set 1: "Champions League" matched "champion" (now excluded before "league"), and "retiring" did not match "retire…" (now "retir…"). After that, no in-domain set 1 question is blocked.
- Catches questions not about F1 (weather, recipes, NBA, World Cup, jokes). Does not catch F1 questions the graph has no data for (tyres, helmet, salary, engine oil), because they contain F1 names. Those stay with the classifier and are a known limitation.

Notes on run 6:
- Idea: a phrase shared by several intents should carry the same weight in each, so it cancels out and the other words decide (as "points" already does for driver and team). "Who won the 2019 German Grand Prix?" -> race facts (the named race decides); "Who won the drivers' title in 2019?" -> season ("title" decides).
- Set 1 almost unchanged (one wrong answer fewer), so nothing broke.
- This is the idea behind IDF (inverse document frequency): words used by many intents get low weight, words used by one intent get high weight. Our weights do this by hand (1 for shared, 3 for specific). Possible future improvement for the report: compute the weights from set 1 automatically.
- Still wrong on set 1: "Who won the championship in 2010?" -> race facts ("championship" is not a keyword; "champion" only matches the whole word).

Notes on run 7 (kept):
- Audit: for every keyword, count which intents' set 1 examples contain it. The run 6 idea had only been applied to "who won"; many other shared words were uneven:

| Word | Before (run 6) | Also common in (set 1 examples) | Change |
| --- | --- | --- | --- |
| podium | driver 1, team 1 | prediction (13), h2h, race | shared 1: driver, team, race, prediction, h2h |
| finish | driver 1, retirements "finished" 1 | prediction (4), team (3), h2h | shared 1: driver, team, retirements, prediction, h2h |
| win / won / victory | driver, team, race (1 each) | season (5), h2h, out of scope | shared 1: driver, team, race, season, h2h |
| points | driver 1, team 1 | season (4), h2h | shared 1: driver, team, season, h2h |
| top 3 | driver 1, team 1, race "top 3 at" 2 | prediction (4) | shared 1: driver, team, race, prediction ("top 3" or "top three") |
| start, grid | qualifying 2 | prediction ("starts 5th", "grid slot") | shared 2: qualifying, prediction |
| cars | team 2 | retirements (3), out of scope (3) | shared 1: team, retirements |
| raced in | race 2 | season (4) | shared 1: race, season |
| where is, country | race | profile ("where is X from") | shared: race, profile |
| results, how did, season | one or two intents | h2h, driver, team | shared 1 |
| topped (season 2) | bug: lemmatized to "top", so it matched every "top 3" (prediction 5) | | removed ("standings" covers it) |
| how many grand prix (season 2) | bug: matched "How many Grand Prix victories…" (driver, team), never a season example | | removed ("held in" covers the trial question) |

- Code: shared words are written once in `SHARED` (keyword, one weight, list of intents), so the weights cannot drift apart again. Every keyword is now wrapped in a group so alternatives like "wins?|won|victory" keep their whole-word boundaries.
- Trial: two questions went from right to unsure (never to wrong): "How often did Ferrari cars reach the chequered flag?" ("cars" now ties team and retirements) and "How many front-row starts did Norris have?" ("start" now ties qualifying and prediction). This is the intended effect: a shared word can no longer decide on its own, so with nothing else in the sentence the classifier asks back.
- Set 1 (the larger check): wrong answers fall from 20 to 5 (rules) and from 14 to 6 (rules + replace), and right answers rise (134 -> 136, 160 -> 169).
- Kept because wrong answers drop sharply on the larger set and the trial losses are "unsure", not wrong. A wrong intent runs the wrong query and gives a confident wrong answer; "unsure" asks the user to rephrase.

Run 2, still failing for embed + replace: "How many races did Leclerc win in 2024?" (-> retirements), "Who was on pole in Baku in 2023?" (-> race facts), "How many Grand Prix were held in 1976?" (all 4 wrong), Lotus, World Cup, engine oil.

## Data check of the example questions (CSVs, 29 Nov 2026)

Every race named in the questions exists with results, qualifying and pit stop rows. Data ends with the 2024 season. Things this check found for entity extraction:

- **Common surnames match more than one driver.** "Hamilton" matches Lewis (id 1) and Duncan (id 708, 1950s). "Verstappen" matches Max (id 830) and his father Jos (id 50). "Schumacher" matches Michael, Ralf and Mick (three). Open decision: always ask back, as the brief says for "Schumacher", or prefer the driver with far more races and say so.
- **Exact name before partial match.** A partial search for "McLaren" finds 5 constructors (McLaren, McLaren-Ford, McLaren-BRM…), "Ferrari" finds 3, "Lotus" finds 9. An exact match ("McLaren" = id 1, "Ferrari" = id 6) should win first, and only a name with no exact match is ambiguous.
- **Grand Prix names change over time.** From 2021 the Brazilian Grand Prix is called the "São Paulo Grand Prix" in the data, so "2021 Brazilian Grand Prix" finds no race by name. Entity extraction needs aliases for renamed races (and could fall back to the circuit, Interlagos, plus the year).
- **"Engine failure" covers three statuses:** Engine, Engine fire, Engine misfire. Member 2 decides which the template counts.
