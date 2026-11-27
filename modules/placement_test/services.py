from collections import defaultdict
from math import ceil

from django.conf import settings

CEFR_LEVELS = settings.CEFR_LEVELS


def calculate_result(questions, levels=None):
    totals = defaultdict(int)
    correct = defaultdict(int)
    test_levels = tuple(levels or CEFR_LEVELS)

    for question in questions:
        level, is_correct = question
        if level not in test_levels or level not in CEFR_LEVELS:
            raise ValueError(f"Unsupported CEFR level: {level}")
        totals[level] += 1
        correct[level] += int(is_correct)

    if not test_levels or any(totals[level] == 0 for level in test_levels):
        raise ValueError("The test must contain questions at every included CEFR level.")

    result_level = test_levels[0]
    for level in test_levels:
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
            for level in test_levels
        },
    }


def answers_match(submitted, expected, options=None):
    if isinstance(expected, bool):
        return submitted is expected
    if isinstance(expected, int) and not isinstance(expected, bool):
        if isinstance(submitted, int) and not isinstance(submitted, bool):
            return submitted == expected
        if isinstance(submitted, str) and isinstance(options, list):
            return (
                0 <= expected < len(options)
                and submitted.strip().casefold()
                == str(options[expected]).strip().casefold()
            )
        return False
    if isinstance(expected, list):
        if isinstance(submitted, str):
            candidate = submitted.strip().casefold()
            return any(
                isinstance(item, str) and item.strip().casefold() == candidate
                for item in expected
            )
        return submitted in expected
    if isinstance(submitted, str) and isinstance(expected, str):
        return submitted.strip().casefold() == expected.strip().casefold()
    return submitted == expected

