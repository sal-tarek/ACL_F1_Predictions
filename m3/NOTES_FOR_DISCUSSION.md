# Notes for discussion

Open points from member 1's work that touch other members' parts. Nothing here is decided yet.

## 1. "Wins" vs "points": how a template knows what was asked

"How many wins did Hamilton get in 2020?" and "How many points did Hamilton get in 2020?" are
the same intent (`driver_performance`) with the same entities (Hamilton, 2020). What differs is
**what to measure**, which is neither the intent nor an entity. The brief's entity types are
drivers, constructors, circuits, races and seasons only.

**What the brief says (Section 2):**

- "A single dynamic template can answer many questions depending on the input parameters, and a
  question type may also need more than one template."
- "Each template … returns named information."
- "End each template with LIMIT or with an aggregation, so the context passed to the language
  model stays small."

**Suggested reading of the brief:**

1. The **intent** picks the family, for example `driver_performance`.
2. The **entities** pick the template inside that family:

   | Entities found | Template |
   | --- | --- |
   | driver + year | driver in a season |
   | driver + circuit | driver at a circuit |
   | driver only | driver's whole career |

3. The **template** returns all the main numbers as named columns in one small row, for example
   points, wins, podiums, races.
4. The **LLM** answers the one that was asked ("11 wins"), using only those rows.

**Alternative:** extract a "measure" slot ("wins", "points") and return only that column. More
precise, but more to extract and more ways to go wrong.

**Suggestion:** the first option. Members 2 (templates) and 3 (prompt) should agree on it.

## 2. The five "can't answer" moments

Each stage has its own case and its own message to the user.

| # | Stage | When | What the user sees | Owner |
| --- | --- | --- | --- | --- |
| 1 | Intent | The classifier is not confident | "Could you rephrase that?" | Member 1 |
| 2 | Intent | Out of scope: not about F1, or a kind of question we have no template for (tyres, salary) | "I don't have the knowledge to answer that." No retrieval trace | Member 1 |
| 3 | Entities | A required entity is missing or matches several | "Which year?" / "Which Schumacher?" | Member 1 |
| 4 | Query | The template ran but returned 0 rows | "The knowledge graph has no data for that question." | Member 2 |
| 5 | LLM | The API call failed | "API connection error", plus a direct reading of the rows | Members 3 and 4 |

**Out of scope (2) vs 0 rows (4):** out of scope never runs a query, because there is no template
for that kind of question ("What tyres did Verstappen use?"). Zero rows means the question type is
supported and its template ran, but nothing matched ("How many poles did Hamilton get in 1985?":
no qualifying data before 1994).

Brief: Section 2 ("questions the graph cannot answer receive a message saying that the assistant
does not have the knowledge"; "if the query returns no rows, say that the knowledge graph has no
data"), Section 3 ("API connection error"), Section 5 ("questions the graph cannot answer, and
questions outside Formula 1 are in this group").

## 3. Other open points

- **The intent list is member 2's part in the brief** ("Section 2: the question types"). Member 1
  drafted it to get started. See `INTENTS.md` and check it together.
- **Surnames that match several drivers:** "Hamilton" (Lewis, Duncan), "Verstappen" (Max, Jos),
  "Schumacher" (Michael, Ralf, Mick). Always ask back as the brief says, or pick the driver with
  far more races and say so?
- **"Engine failure"** covers three statuses (Engine, Engine fire, Engine misfire). Which ones does
  the retirements template count? (member 2)
- **Podium prediction pre-fill:** which of the M1 model's 9 features can come from a chat message
  (for example "starts 5th" = `grid_clean`)? (members 1 and 2)
- **Driver age (`driver_profile`, "How old is Lewis Hamilton?"):** the graph stores the birth date
  (`dob`), not the age. If the LLM works out the age itself, the number is not in the rows, and the
  brief says to quote numbers exactly from the context. Suggestion: the template computes the age
  in Cypher (for example `duration.between(d.dob, date()).years AS age`) so it is in the rows.
  (member 2)
- **Renamed races:** from 2021 the data calls the Brazilian Grand Prix the "São Paulo Grand Prix".
  Entity extraction maps the old name with an alias.
