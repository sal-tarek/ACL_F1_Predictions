"""Member 2 (Daniel): graph retrieval layer.

run_template(intent, params) -> RetrievalResult  (see pipeline/contracts.py)
Intents without a real template yet fall back to the stub, so the app keeps working.
"""
from .router import run_template  # noqa: F401
