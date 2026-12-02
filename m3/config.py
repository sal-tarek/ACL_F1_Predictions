"""App configuration. API keys are NOT here: they come from environment
variables or .streamlit/secrets.toml (both git-ignored)."""
import os
from pathlib import Path

ROOT = Path(__file__).parent
LOG_PATH = Path(os.environ.get("F1_LOG_PATH", ROOT / "logs" / "turns.jsonl"))

# Models the user can pick in the chat (Member 3 fills in the real ids).
MODELS = [
    "stub/llama-3.1-8b",
    "stub/llama-3.3-70b",
    "stub/qwen-2.5-32b",
    "stub/always-fails",   # demo of the "API connection error" path; remove later
]
DEFAULT_MODELS = (MODELS[0], MODELS[1])

API_ERROR_TEXT = "API connection error"
NO_DATA_TEXT = "The knowledge graph has no data for that question."
OUT_OF_SCOPE_TEXT = ("I don't have the knowledge to answer that. I can answer questions "
                     "about Formula 1 drivers, teams, races, circuits, qualifying, pit stops, "
                     "retirements and seasons in my knowledge graph, or predict a podium finish.")
REPHRASE_TEXT = ("Could you rephrase that? For example: “How many wins did Lewis Hamilton "
                 "have in 2019?” or “Who won the 2019 German Grand Prix?”")
