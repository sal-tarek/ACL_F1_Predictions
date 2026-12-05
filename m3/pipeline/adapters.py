"""THE ONLY FILE TO EDIT WHEN PLUGGING IN A TEAMMATE'S REAL MODULE.

Each function has a fixed signature (see pipeline/contracts.py). Until a part
is ready, it comes from /stubs (fake data).

Member 1 (Salma): LIVE when the CSVs in ../data exist (her name lists are
built from them); otherwise the stub is used. Force with F1_NLU=member1|stub.
"""
from __future__ import annotations

import os

from pipeline import member1_bridge as _m1

# ---- Member 1: intent classification + entity extraction --------------------
_nlu = os.environ.get("F1_NLU", "auto")
if _nlu == "member1" or (_nlu == "auto" and _m1.data_available()):
    classify_intent = _m1.classify_intent        # Salma's mentions_f1 + replace_names + rules
    extract_entities = _m1.extract_entities      # interim, until Salma's Part B lands
    warm_up = _m1.warm_up
    NLU_SOURCE = f"member1 ({_m1.CLASSIFIER}+replace)"
else:
    from stubs.stub_nlu import classify_intent, extract_entities  # noqa: F401
    warm_up = lambda: None  # noqa: E731
    NLU_SOURCE = "stub (no ../data CSVs found)"
#   classify_intent(message: str) -> IntentResult
#   extract_entities(message: str) -> Extraction

# ---- Member 2 (Daniel): Cypher templates + prediction ---------------------------
# LIVE when the Neo4j graph is reachable (intents without a template yet still use
# the stub inside it); otherwise the stub. Force with F1_RETRIEVAL=graph|stub.
_ret = os.environ.get("F1_RETRIEVAL", "auto")
if _ret == "graph" or _ret == "auto" and __import__("retrieval.db").db.available():
    from retrieval import run_template                                  # noqa: E402,F401
    from retrieval.narrow import narrow_by_season                       # noqa: E402,F401
    RETRIEVAL_SOURCE = "graph (Neo4j)"
else:
    from stubs.stub_retrieval import run_template                       # noqa: E402,F401
    narrow_by_season = lambda ext: ext  # noqa: E731
    RETRIEVAL_SOURCE = "stub (Neo4j not reachable)"
#   run_template(intent: str, params: dict) -> RetrievalResult
#   narrow_by_season(ext: Extraction) -> Extraction   (the message's year settles ambiguous names)
# Prediction: the saved Milestone 1 model (models/c_gb, written once by
# tools/export_m1_model.py); the stub only if those files are missing. Force with F1_PREDICT=model|stub.
_pred = os.environ.get("F1_PREDICT", "auto")
if _pred == "model" or _pred == "auto" and __import__("predictor").available():
    from predictor import predict, known_race_features                  # noqa: E402,F401
    PREDICT_SOURCE = "saved Milestone 1 model (C-GB)"
else:
    from stubs.stub_predict import predict, known_race_features         # noqa: E402,F401
    PREDICT_SOURCE = "stub (models/c_gb not found)"
#   predict(features: dict, context: dict) -> PredictionResult
#   known_race_features(driver, race, season) -> dict | None   (form defaults for a race in the data)
#   predict(features: dict, context: dict) -> PredictionResult

# ---- Member 3 (Layla): LLM layer --------------------------------------------------
from stubs.stub_llm import generate_answer, explain_prediction          # noqa: E402,F401
#   generate_answer(model, question, intent, entities, retrieval) -> LLMResult
#   explain_prediction(model, context, features, probability, predicted_class,
#                      contributions, graph_facts) -> LLMResult
#   Both may RAISE on any API problem; the integration layer catches it and
#   shows only "API connection error".
