"""Read set 1 (set1_examples.md) into a dict: intent -> list of example questions."""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_examples(path=HERE / "set1_examples.md"):
    examples = {}
    intent = None
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith("## "):
            intent = line[3:].strip()
            examples[intent] = []
        elif line.startswith("- ") and intent:
            examples[intent].append(line[2:].strip())
    return examples


if __name__ == "__main__":
    for intent, qs in load_examples().items():
        print(f"{intent:25s} {len(qs)} examples")
