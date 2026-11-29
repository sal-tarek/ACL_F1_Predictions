"""Name replacing: a preprocessing step you can switch on or off.

'How did Norris do in 2023?' -> 'How did [DRIVER] do in [YEAR]?'
"""

import re

from names import plain

# Words that are also a driver, team or circuit name but usually mean
# something else in a question. Grow this list when the trial shows a problem.
SKIP = {"driver", "will", "may", "march", "can", "long", "hill", "brown", "bell", "miles", "rose", "young", "the"}


def replace_names(message, names):
    """Return (replaced message, list of what was found).

    Longest names are tried first, so 'German Grand Prix' wins over 'German'.
    Each found item is (kind, the words matched, the possible values).
    """
    text = plain(message)
    found = []

    # Years and year words first.
    for year in re.findall(r"\b(19[5-9]\d|20[0-4]\d)\b", text):
        found.append(("YEAR", year, [int(year)]))
    text = re.sub(r"\b(19[5-9]\d|20[0-4]\d)\b", "[YEAR]", text)

    candidates = []
    for kind, table in names.items():
        for key, values in table.items():
            if key not in SKIP and len(key) > 2:
                candidates.append((len(key), kind, key, values))
    candidates.sort(reverse=True)

    for _, kind, key, values in candidates:
        pattern = r"\b" + re.escape(key) + r"(?:'s)?\b"
        if re.search(pattern, text):
            found.append((kind, key, values))
            text = re.sub(pattern, f"[{kind}]", text)

    return text, found


if __name__ == "__main__":
    from names import load_names

    names = load_names()
    for q in ["How did Norris do in 2023?",
              "How did Mercedes do in 2019?",
              "Who won the 2019 German Grand Prix?",
              "Was Pérez or Verstappen faster at Red Bull?",
              "Will Leclerc get a podium at the 2024 Monaco Grand Prix?"]:
        text, found = replace_names(q, names)
        print(q, "\n  ->", text, "\n    ", [(k, w) for k, w, _ in found])
