"""NFC/whitespace transcription scoring; keep case, accents and punctuation."""
import unicodedata

POLICY = "nfc-whitespace-v1"


def canonical_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def edit_distance(reference, prediction) -> int:
    if len(reference) < len(prediction):
        reference, prediction = prediction, reference
    previous = list(range(len(prediction) + 1))
    for row, expected in enumerate(reference, 1):
        current = [row]
        for column, actual in enumerate(prediction, 1):
            current.append(min(current[-1] + 1, previous[column] + 1,
                               previous[column - 1] + (expected != actual)))
        previous = current
    return previous[-1]


def score_text(reference: str, prediction: str) -> dict:
    expected, actual = canonical_text(reference), canonical_text(prediction)
    characters, words = len(expected), len(expected.split())
    char_edits = edit_distance(expected, actual)
    word_edits = edit_distance(expected.split(), actual.split())
    return {"reference_chars": characters, "reference_words": words,
            "char_edits": char_edits, "word_edits": word_edits,
            "cer": char_edits / characters if characters else None,
            "wer": word_edits / words if words else None}


def aggregate(scores: list[dict]) -> dict:
    totals = {key: sum(score[key] for score in scores)
              for key in ("reference_chars", "reference_words", "char_edits", "word_edits")}
    return {**totals, "pages": len(scores),
            "cer": totals["char_edits"] / totals["reference_chars"] if totals["reference_chars"] else None,
            "wer": totals["word_edits"] / totals["reference_words"] if totals["reference_words"] else None}
