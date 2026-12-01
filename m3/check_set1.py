"""Sanity check: run the rule-based classifier on every set 1 question.

Set 1 is what the keywords were written from, so this is NOT a real score.
It only checks that the rules work as intended. Real scores come from the
trial questions (while improving) and set 2 (final).

Usage (from inside m3/):
    ../.venv/bin/python check_set1.py           # summary + every miss
    ../.venv/bin/python check_set1.py --replace # same, with name replacing on
"""

import sys

from classify_rules import classify_rules, scores_rules
from examples import load_examples
from names import load_names
from preprocess import replace_names

use_replace = "--replace" in sys.argv
examples = load_examples()
names = load_names()

right = unsure = wrong = 0
for correct_intent, questions in examples.items():
    for question in questions:
        text = replace_names(question, names)[0] if use_replace else question
        guess = classify_rules(text)

        if guess == correct_intent:
            right += 1
        elif guess == "unsure":
            unsure += 1
        else:
            wrong += 1

        if guess != correct_intent:
            top2 = [(intent, score) for intent, score, _ in scores_rules(text)[:2]]
            print(f"{correct_intent:24s} -> {guess:24s} | {question}  {top2}")

total = right + unsure + wrong
print(f"\nName replacing {'on' if use_replace else 'off'}: "
      f"{right}/{total} right, {unsure} unsure, {wrong} wrong")
