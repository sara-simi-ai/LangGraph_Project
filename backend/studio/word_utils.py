from __future__ import annotations
import re


def count_words(text: str) -> int:
    return len(text.split()) if text else 0


def words_per_minute_estimate(minutes: float, wpm: int = 130) -> int:
    return max(1, round(minutes * wpm))


def in_range(word_count: int, target: int, tolerance: float = 0.15) -> bool:
    low = target * (1 - tolerance)
    high = target * (1 + tolerance)
    return low <= word_count <= high


def clamp_text_to_word_budget(
    text: str, target: int, tolerance: float = 0.15
) -> tuple[str, bool, str]:
    """Deterministically prevents a model from exceeding the permitted budget."""
    wc = count_words(text)
    upper = max(1, round(target * (1 + tolerance)))
    if wc <= upper:
        return text, False, f"אורך תקין ({wc} מילים, יעד {target})"

    sentences = [p for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p]
    kept: list[str] = []
    total = 0
    for sentence in sentences:
        n = count_words(sentence)
        if kept and total + n > upper:
            break
        kept.append(sentence)
        total += n
        if total >= upper:
            break

    trimmed = " ".join(kept).strip()
    return (
        trimmed,
        True,
        f"הטקסט נחתך בקוד מ-{wc} ל-{count_words(trimmed)} מילים (יעד {target})",
    )


def dynamic_segment_budget(total_target_words: int, segment_weights: list[float]) -> list[int]:
    total_weight = sum(segment_weights) or 1.0
    budgets = [
        max(1, round(total_target_words * (w / total_weight)))
        for w in segment_weights
    ]
    if budgets:
        budgets[-1] += total_target_words - sum(budgets)
        if budgets[-1] < 1:
            budgets[-1] = 1
    return budgets
