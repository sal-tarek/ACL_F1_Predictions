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
| 4 | How many races did Alonso and Hamilton drive together as teammates? | shared races count |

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

## Plan

**Part A, intent classification (now):**
1. Go over set 1 together.
2. Write the rule-based classifier from set 1.
3. Write ~20 trial questions (the validation set: new sentences, not in set 1).
4. Experiment with all 4 variants and improve. Tune only on the trial questions.
5. Set 2 (50+ labelled questions) for the final accuracy and confusion matrices.

**Part B, entity extraction and the cache (after A):** turn found names into exact drivers, teams, circuits and races; ask back when missing or ambiguous; keep the cache for follow-ups. `replace_names()` already finds the names.

## Data check of the example questions (CSVs, 29 Nov 2026)

Every race named in the questions exists with results, qualifying and pit stop rows. Data ends with the 2024 season. Things this check found for entity extraction:

- **Common surnames match more than one driver.** "Hamilton" matches Lewis (id 1) and Duncan (id 708, 1950s). "Verstappen" matches Max (id 830) and his father Jos (id 50). "Schumacher" matches Michael, Ralf and Mick (three). Open decision: always ask back, as the brief says for "Schumacher", or prefer the driver with far more races and say so.
- **Exact name before partial match.** A partial search for "McLaren" finds 5 constructors (McLaren, McLaren-Ford, McLaren-BRM…), "Ferrari" finds 3, "Lotus" finds 9. An exact match ("McLaren" = id 1, "Ferrari" = id 6) should win first, and only a name with no exact match is ambiguous.
- **Grand Prix names change over time.** From 2021 the Brazilian Grand Prix is called the "São Paulo Grand Prix" in the data, so "2021 Brazilian Grand Prix" finds no race by name. Entity extraction needs aliases for renamed races (and could fall back to the circuit, Interlagos, plus the year).
- **"Engine failure" covers three statuses:** Engine, Engine fire, Engine misfire. Member 2 decides which the template counts.
