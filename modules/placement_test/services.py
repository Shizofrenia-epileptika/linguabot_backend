from collections import defaultdict
from math import ceil

from django.conf import settings

CEFR_LEVELS = settings.CEFR_LEVELS


def calculate_result(questions):
    totals = defaultdict(int)
    correct = defaultdict(int)

    for question in questions:
        level, is_correct = question
        if level not in CEFR_LEVELS:
            raise ValueError(f"Unsupported CEFR level: {level}")
        totals[level] += 1
        correct[level] += int(is_correct)

    if any(totals[level] == 0 for level in CEFR_LEVELS):
        raise ValueError("The test must contain questions at every CEFR level.")

    result_level = "A1"
    for level in CEFR_LEVELS:
        if correct[level] < ceil(totals[level] * 2 / 3):
            break
        result_level = level

    total_questions = sum(totals.values())
    correct_answers = sum(correct.values())
    return {
        "result_level": result_level,
        "correct": correct_answers,
        "total": total_questions,
        "percentage": round(correct_answers * 100 / total_questions),
        "by_level": {
            level: {"correct": correct[level], "total": totals[level]}
            for level in CEFR_LEVELS
        },
    }


def answers_match(submitted, expected):
    if isinstance(submitted, str) and isinstance(expected, str):
        return submitted.strip().casefold() == expected.strip().casefold()
    return submitted == expected
