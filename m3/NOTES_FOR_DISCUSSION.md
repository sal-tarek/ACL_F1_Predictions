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

## 2. Other open points

- **The intent list is member 2's part in the brief** ("Section 2: the question types"). Member 1
  drafted it to get started. See `INTENTS.md` and check it together.
- **Surnames that match several drivers:** "Hamilton" (Lewis, Duncan), "Verstappen" (Max, Jos),
  "Schumacher" (Michael, Ralf, Mick). Always ask back as the brief says, or pick the driver with
  far more races and say so?
- **"Engine failure"** covers three statuses (Engine, Engine fire, Engine misfire). Which ones does
  the retirements template count? (member 2)
- **Podium prediction pre-fill:** which of the M1 model's 9 features can come from a chat message
  (for example "starts 5th" = `grid_clean`)? (members 1 and 2)
- **Renamed races:** from 2021 the data calls the Brazilian Grand Prix the "São Paulo Grand Prix".
  Entity extraction maps the old name with an alias.
