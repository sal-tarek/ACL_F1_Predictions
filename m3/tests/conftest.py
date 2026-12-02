import os
import sys

# Tests of the integration layer run on the stubs, so they don't need the CSVs.
# tests/test_member1_bridge.py exercises Salma's real code on tiny fixture CSVs.
os.environ.setdefault("F1_NLU", "stub")
HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
