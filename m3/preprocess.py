"""Name replacing: a preprocessing step you can switch on or off.

'How did Norris do in 2023?' -> 'How did [DRIVER] do in [YEAR]?'
"""

import re

from names import plain

# Words that are also a driver, team or circuit name but usually mean
# something else in a question. Grow this list when the trial shows a problem.
SKIP = {"driver", "will", "may", "march", "can", "long", "hill", "brown", "bell", "miles", "rose", "young", "the"}


# Words that only make sense in an F1 question. Deliberately leaves out general
# words such as "win", "car" or "fast", which also appear in other topics.
F1_WORDS = re.compile(
    r"\b(f1|formula (1|one)|grand prix|gp|races?|racing|raced|drivers?|teams?|"
    r"constructors?|teammates?|poles?|pit\w*|podiums?|champion\w*(?! league)|title|seasons?|"
    r"laps?|qualif\w*|circuits?|tracks?|grid|standings|dnfs?|retir\w*|overtak\w*|"
    r"chequered flag|winners?|calendar|rounds?|points)\b"
)


def mentions_f1(message, names):
    """Out-of-scope check (not similarity): does the message name anything F1
    (a driver, team, circuit or Grand Prix) or use an F1 word?

    The brief says a message must not be marked out of scope by similarity
    alone. This check is separate from both classifiers: a message with no F1
    name and no F1 word is out of scope, whatever the classifier guessed.
    """
    if F1_WORDS.search(plain(message)):
        return True
    _, found = replace_names(message, names)
    return any(kind != "YEAR" for kind, _, _ in found)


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
