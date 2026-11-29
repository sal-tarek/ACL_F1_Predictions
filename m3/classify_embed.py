"""Embedding-similarity intent classifier.

1. Embed every set 1 example once.
2. Embed the message.
3. Score each intent by its closest example (cosine similarity).
4. Best score too low, or too close to the second best -> "unsure" (ask to rephrase).
"""

import os

# The venv also has TensorFlow (from M1). We only use PyTorch, so tell
# transformers not to load TensorFlow (it fails with Keras 3).
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

from sentence_transformers import SentenceTransformer

UNSURE = "unsure"
MODEL_NAME = "all-MiniLM-L6-v2"  # 384 dimensions
MIN_SCORE = 0.40                 # to tune on the trial questions
MARGIN = 0.03                    # to tune on the trial questions


def build(examples, model_name=MODEL_NAME):
    """Embed all examples once. Returns everything classify() needs."""
    model = SentenceTransformer(model_name)
    texts, labels = [], []
    for intent, questions in examples.items():
        for q in questions:
            texts.append(q)
            labels.append(intent)
    vectors = model.encode(texts, normalize_embeddings=True)
    return {"model": model, "vectors": vectors, "labels": labels, "texts": texts}


def scores_per_intent(message, clf):
    """Cosine similarity of the message to each intent's closest example, best first."""
    v = clf["model"].encode([message], normalize_embeddings=True)[0]
    sims = clf["vectors"] @ v  # vectors are normalised, so this is cosine similarity
    best = {}
    for label, s in zip(clf["labels"], sims):
        best[label] = max(best.get(label, -1.0), float(s))
    return sorted(best.items(), key=lambda kv: kv[1], reverse=True)


def classify_embed(message, clf, min_score=MIN_SCORE, margin=MARGIN):
    """Return (intent or UNSURE, the ranked scores)."""
    ranked = scores_per_intent(message, clf)
    (top, s1), (_, s2) = ranked[0], ranked[1]
    if s1 < min_score or s1 - s2 < margin:
        return UNSURE, ranked
    # Brief: out of scope must not come from similarity alone.
    # TODO tomorrow: add a second check before accepting "out_of_scope".
    return top, ranked
