# Improvements log: session state, integration and the app (Member 4)

Every problem found while building and testing the app, why it happened, and what was done.
This is the source for the report's **Improvements**, **Error analysis** and **Remaining
limitations** sections. Add a new entry each time something is found. Never delete an
entry: mark it fixed instead.

**How it was found** is one of: unit test, end-to-end test (with Member 1's real code),
running the app in a browser, or design review.

---

## Summary

| # | Problem | Stage | Status |
|---|---|---|---|
| 1 | Old year range kept after "And in 2020?" | cache | Fixed |
| 2 | Cached circuit sent with a new race question | cache | Fixed |
| 3 | Ambiguous name silently filled from the cache | cache / clarification | Fixed |
| 4 | Messages processed at the same time, replies out of order | integration | Fixed |
| 5 | Reply to a clarification that isn't an answer got stuck | clarification | Fixed |
| 6 | Shared surname in the reply matched every option | clarification | Fixed |
| 7 | Second driver given as a reply landed in the wrong slot | clarification | Fixed |
| 8 | Race without a year ran the query anyway | entities | Fixed |
| 9 | Driver order in head-to-head didn't follow the message | entities | Fixed |
| 10 | Same driver named twice became a head-to-head | entities | Fixed |
| 11 | Out of scope could come from embedding similarity alone | intent | Fixed |
| 12 | A confident "out of scope" could swallow a follow-up | intent | Fixed |
| 13 | Template received slots it doesn't use | retrieval | Fixed |
| 14 | Grid position from one prediction stayed in the cache | cache | Fixed |
| 15 | A bug in one stage could crash the whole app | integration | Fixed |
| 16 | Out-of-range value pre-filled from chat bypassed widget limits | prediction input | Fixed |
| 17 | Pre-filled values didn't appear when arriving from the chat | UI | Fixed |
| 18 | Switching view from the chat raised a Streamlit error | UI | Fixed |
| 19 | "Default" fields were not visibly grey | UI | Fixed |
| 20 | Classifier crashed on a fresh machine (WordNet missing) | setup | Fixed (documented) |
| 21 | Common surnames always ask back (Hamilton, Verstappen) | entities | **Open: team decision** |
| 22 | Answer shows cached entities the template didn't use | UI / trace | Fixed |
| 23 | Theme CSS turned Streamlit's icons into words ("keyboard_double_…") | UI | Fixed |
| 24 | Fonts fell back to a serif font when Google Fonts could not load | UI | Fixed |
| 25 | Interactive graph (700 KB each) slowed the chat as answers piled up | UI / performance | Fixed |
| 26 | Graph page pulled files from outside sites (CDN) and broken local paths | UI / offline | Fixed |
| 27 | Graph drawn inside the closed trace panel had zero size | UI | Fixed |
| 28 | Cache-change toasts were lost on rerun, and too many per turn | UI | Fixed |
| 29 | Each answer re-streamed word by word on every rerun | UI | Fixed |
| 30 | Animations could slow the live evaluation | UI / demo | Fixed |
| 31 | SHAP value labels clipped at the chart edge | UI | Fixed |
| 32 | `pip install pyvis` failed on Windows (needs IPython) | setup | Fixed |
| 33 | Test fixture CSVs were silently left out of the repo | setup / tests | Fixed |
| 34 | Deprecation warning on Streamlit 1.68 (`components.html`) | UI / compatibility | Fixed |

---

## Details

### 1. Old year range kept after "And in 2020?"
- **Problem:** after "How reliable was Williams between 2014 and 2021?", the follow-up "And in 2020?"
  kept `year_from=2014, year_to=2021` **and** added `season=2020`, so the template got contradictory years.
- **Cause:** the cache replaced only the slot named (`season`), but `season` and the range describe the same thing.
- **Fix:** slot **groups**. Naming any time slot replaces the whole time group (`season`, `year_from`, `year_to`).
- **Found by:** design review. **Test:** `test_range_replaced_by_single_season`.

### 2. Cached circuit sent with a new race question
- **Problem:** "How many wins did Hamilton have at Silverstone before 2020?", then "Who won the German Grand Prix?"
  → "2019" sent `circuit = Silverstone Circuit` together with `race = German Grand Prix`.
- **Cause:** race and circuit both say *where*, but the cache treated them as independent slots.
- **Fix:** a second slot group, **place** (`race`, `circuit`): naming one drops the other.
- **Found by:** end-to-end test with Member 1's real classifier. **Tests:** `test_full_flow_with_member1`,
  `test_place_group_race_replaces_cached_circuit`.

### 3. Ambiguous name silently filled from the cache
- **Problem:** after a Hamilton question, "How many wins did Schumacher have in 2004?" could keep the
  cached driver (Hamilton), because the extractor returned no single driver.
- **Cause:** the merge filled every empty slot from the cache, including a slot that was ambiguous in the message.
- **Fix:** an ambiguous slot is removed before merging, and the assistant asks "Which one do you mean: …?".
- **Found by:** design review. **Test:** `test_ambiguous_does_not_reuse_cached_driver`.

### 4. Messages processed at the same time, replies out of order
- **Problem:** typing "Lewis" before the "Which Hamilton?" turn had finished gave replies in the wrong
  order, and "Lewis" was treated as a new (out-of-scope) message instead of the answer.
- **Cause:** Streamlit starts a new script run when a message arrives, even while the previous run is
  still processing, so two turns ran at the same time on the same session.
- **Fix:** a per-session lock (`SessionState.lock`), so turns run one after another.
- **Found by:** running the app in a browser with fast typing. Checked in the turn log: turns 1–5 in order.

### 5. Reply to a clarification that isn't an answer got stuck
- **Problem:** after "Which Grand Prix do you mean?", a user who asks something new instead would be stuck.
- **Fix:** if the reply doesn't fill the asked slot, the pending question is dropped and the message is
  handled as a new question.
- **Found by:** design review. **Test:** `test_unrelated_reply_to_clarification_is_new_question`.

### 6. Shared surname in the reply matched every option
- **Problem:** replying "Michael Schumacher" to "Michael, Ralf or Mick Schumacher?" matched all three,
  because each shares the word "schumacher".
- **Fix:** words that every option shares are ignored when matching. A number ("1") also works.
- **Found by:** design review. **Tests:** `test_ambiguous_driver_then_answer`, `test_ambiguous_answer_by_number`.

### 7. Second driver given as a reply landed in the wrong slot
- **Problem:** for "Which second driver should I compare with?", the extractor puts the name in `driver`,
  which overwrote the first driver.
- **Fix:** when the asked slot is `driver2`, the extracted `driver` is moved to `driver2`.
- **Found by:** design review.

### 8. Race without a year ran the query anyway
- **Problem:** "Who won the German Grand Prix?" has a race but no year. The German GP was held in many years.
- **Fix:** `NEEDS_YEAR` rule. A race without a season asks "Which year?", as agreed in `INTENTS.md`.
- **Found by:** reading `INTENTS.md`. **Test:** `test_full_flow_with_member1`.

### 9. Driver order in head-to-head didn't follow the message
- **Problem:** `replace_names()` returns names longest-first, so "Norris or Ricciardo" could become
  driver = Ricciardo, driver2 = Norris.
- **Fix:** the bridge sorts found names by their position in the message.
- **Found by:** bridge test. **Test:** `test_extract_two_drivers_team_in_order`.

### 10. Same driver named twice became a head-to-head
- **Problem:** "Lewis Hamilton … Hamilton" could fill both `driver` and `driver2` with the same person.
- **Fix:** a driver already in `driver` is not added again.
- **Found by:** design review.

### 11. Out of scope could come from embedding similarity alone
- **Problem:** the brief forbids marking a message out of scope by similarity alone. With the embedding
  classifier, an F1 message whose nearest examples were out of scope would be refused.
- **Fix:** Salma's `mentions_f1()` check decides out of scope first. If it passes, an `out_of_scope` guess
  from embeddings becomes "please rephrase".
- **Found by:** reading `classify_embed.py` (its TODO) against the brief.

### 12. A confident "out of scope" could swallow a follow-up
- **Problem:** a short follow-up such as "2021?" could be classified out of scope and refused.
- **Fix:** a short follow-up with entities, after a cached intent, keeps the cached intent. Long off-topic
  questions are still refused, and **the cache is never cleared by a refusal**.
- **Found by:** design review. **Test:** `test_spec_followup_sequence`.

### 13. Template received slots it doesn't use
- **Problem:** the cache can hold a driver, a team and a circuit at once. Passing all of them to every
  template makes the parameters confusing in the trace and log.
- **Fix:** `params_for(intent, …)` passes only the slots that intent's template uses (`uses` in `intents.py`).
- **Found by:** design review.

### 14. Grid position from one prediction stayed in the cache
- **Problem:** "from P3" for Norris would pre-fill P3 for a later prediction about another driver.
- **Fix:** `grid_position` is prediction-only and is never cached.
- **Found by:** design review.

### 15. A bug in one stage could crash the whole app
- **Fix:** each turn runs inside a try/except. The user sees "Something went wrong…", and the full
  traceback goes to the log (`event = pipeline_error`). A template error gets its own message
  (`retrieval_error`). An LLM error shows "API connection error" plus a direct reading of the rows.
- **Found by:** design review. **Test:** `test_api_failure_shows_fallback`.

### 16. Out-of-range value pre-filled from chat bypassed widget limits
- **Problem:** widget min/max only stop typing. A value pre-filled from the chat ("from P30") could still
  reach the model.
- **Fix:** validation runs on the server for every Predict (`validate_features`). A missing,
  non-numeric, non-whole or out-of-range value is refused with a clear message, and no probability is shown.
- **Found by:** design review, checked in the browser (P30 refused). **Test:** `test_feature_validation`.

### 17. Pre-filled values didn't appear when arriving from the chat
- **Problem:** Streamlit widgets keep their old value, so new pre-filled values were ignored.
- **Fix:** widget keys carry a version number that changes with each pre-fill, so fresh widgets are created
  with the new values.
- **Found by:** running the app.

### 18. Switching view from the chat raised a Streamlit error
- **Problem:** setting the view after the view radio button was drawn isn't allowed.
- **Fix:** the chat stores the requested view, and it is applied at the start of the next run, before the
  radio button is drawn.
- **Found by:** running the app.

### 19. "Default" fields were not visibly grey
- **Problem:** the grey label colour was too subtle to notice.
- **Fix:** labels end with "— default", and injected CSS greys and italicises the value of those inputs.
  Edited fields lose the grey.
- **Found by:** screenshot review.

### 20. Classifier crashed on a fresh machine (WordNet missing)
- **Problem:** Salma's lemmatizer needs NLTK's WordNet data, which isn't installed with `pip install nltk`.
- **Fix:** documented in `requirements.txt` and `INTEGRATION.md` (`python -m nltk.downloader wordnet`).
- **Found by:** setting up the repo in a clean environment.

### 21. Common surnames always ask back (open)
- **Problem:** "Hamilton" matches Lewis and Duncan, and "Verstappen" matches Max and Jos, so the most
  common demo questions always get a clarifying question.
- **Options:** (a) keep asking, which is what the brief says; (b) prefer the driver with far more races and
  say so in the answer.
- **Owner:** team decision (`NOTES_FOR_DISCUSSION.md` §3).

### 22. Answer shows cached entities the template didn't use
- **Problem:** after a Hamilton question, the German GP answer's "Entities used" line also listed
  `driver = Lewis Hamilton (cache)`, although the race template doesn't use the driver. The parameters
  were correct; only the display was misleading.
- **Fix:** the trace now records `used`, the slots the intent's template actually receives. The answer
  shows only those ("Used in the query"). The trace's entity table marks them with ✓, and the full
  cache stays in the sidebar.
- **Found by:** browser screenshot. **Test:** `test_full_flow_with_member1` (asserts `used`).

### 23. Theme CSS turned Streamlit's icons into words
- **Problem:** after the F1 theme was added, the sidebar showed "keyboard_double_…" and the expander
  showed "_arrow_right Retrieval trace".
- **Cause:** Streamlit draws icons as ligatures of an icon font. A broad font rule
  (`[class*="st-"]`) replaced that font, so the icon names showed as text.
- **Fix:** the font is set only on text elements, and the icon font is restored explicitly.
- **Found by:** screenshot review.

### 24. Fonts fell back to a serif font when Google Fonts could not load
- **Problem:** with no internet (as in the test sandbox, and possibly the evaluation room), the
  podium name and gauge title showed in a serif font.
- **Fix:** every font rule has a fallback stack (`'Titillium Web', 'Segoe UI', sans-serif`;
  `'JetBrains Mono', Consolas, monospace`).
- **Found by:** screenshot review.

### 25. Interactive graph slowed the chat as answers piled up
- **Problem:** each interactive subgraph page is about 700 KB (the graph library is embedded so it
  works offline). Drawing one for every answer in the history made each rerun slower.
- **Fix:** only the newest graph answer is interactive by default. Older ones show the static drawing,
  with a toggle to make them interactive. Node table, edge table and relationship statements are always shown.
- **Found by:** measuring the generated page size.

### 26. Graph page pulled files from outside sites
- **Problem:** pyvis's page linked Bootstrap from a CDN and `../node_modules/vis` (a broken path),
  so it depended on the internet and logged errors.
- **Fix:** the graph library is embedded (`cdn_resources="in_line"`), and the unused external links
  are removed. The drawing works offline.
- **Found by:** inspecting the generated HTML.

### 27. Graph drawn inside the closed trace panel had zero size
- **Problem:** the subgraph is created while the "Retrieval trace" panel is closed, so the graph
  library measured a 0×0 area. When opened, nodes were off-screen.
- **Fix:** the graph re-fits when its area changes size (ResizeObserver), and after the layout settles.
- **Found by:** browser screenshot.

### 28. Cache-change toasts were lost on rerun, and too many per turn
- **Problem:** a toast shown just before `st.rerun()` disappears. Replacing a year range also produced
  three toasts ("season → 2016", "year_from cleared", "year_to cleared").
- **Fix:** toasts are queued in the session and shown at the start of the next run, as one toast per
  turn ("Cache: season → 2016 · year_from, year_to cleared").
- **Found by:** browser screenshot.

### 29. Each answer re-streamed word by word on every rerun
- **Problem:** streaming every answer would replay old answers whenever anything was clicked.
- **Fix:** only the newest turn streams, once. History is shown instantly.
- **Found by:** design review.

### 30. Animations could slow the live evaluation
- **Fix:** a **Fast demo mode** toggle in the sidebar turns off the lights-out loader, streaming and
  podium animation (a CSS rule disables all animations). Nothing the brief requires is ever hidden
  behind an animation: the cache, trace, model ids and error text are always plain elements.
- **Found by:** playbook rule ("animation never hides or delays anything the brief requires").

### 31. SHAP value labels clipped at the chart edge
- **Fix:** the x-axis gets 30% padding on both sides, so the +/- labels fit.
- **Found by:** screenshot review.

### 32. `pip install pyvis` failed on Windows (needs IPython)
- **Problem:** on a teammate's Windows laptop (Python 3.13, slow network), pip could not resolve
  pyvis's `ipython` dependency, so the interactive graph could not be installed.
- **Cause:** pyvis is a notebook tool that requires IPython, which the app never uses.
- **Fix:** removed pyvis. The app ships the graph library it actually needs
  (`ui/vendor/vis-network.min.js`, v9.1.2, MIT/Apache-2.0) and builds the page itself, so there is
  one less package to install, and it works offline on any evaluation laptop. Data is embedded as JSON
  with `</` escaped, so a name in the data cannot break the page.
- **Found by:** installing on the team's Windows machine.

### 33. Test fixture CSVs were silently left out of the repo
- **Problem:** the tests passed locally but 15 failed on a clean copy of the pushed branch.
- **Cause:** the repo's `.gitignore` excludes every folder named `data/` (for the real CSVs), which also
  matched `m3/tests/fixtures/data/` (four tiny fake CSVs the tests use). Git skipped them without a warning.
- **Fix:** an exception in `.gitignore` (`!m3/tests/fixtures/data/`). The real `data/` stays ignored.
- **Found by:** running the tests on a fresh copy of the branch (`git archive`) before sending the update.

### 34. Deprecation warning on Streamlit 1.68 (`components.html`)
- **Problem:** on a teammate's machine (Streamlit 1.68) the log warned that `st.components.v1.html`
  will be removed and should be replaced with `st.iframe`.
- **Fix:** a small helper uses `st.iframe` when available and falls back to `components.html` on older
  versions, so the app works on both. Only our own generated graph page is embedded (data inside it is
  escaped JSON), which is what `st.iframe` allows.
- **Found by:** running the app on the team's Windows machine; checked on Streamlit 1.67 and 1.68.
