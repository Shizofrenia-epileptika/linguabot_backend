import json
from functools import lru_cache

from django.conf import settings


NON_EXPLAINABLE_RULE_IDS = frozenset(
    {"word_choice", "spelling", "dependent_preposition", "other"}
)
CRUDE_ERROR_RULE_IDS = (
    "present_simple_s",
    "present_simple_s_extra",
    "present_simple_no_do",
    "present_simple_do_does",
    "present_simple_base_after_does",
    "be_vs_do",
    "question_word_order",
    "word_order",
    "modal_base_verb",
    "modal_no_do",
    "past_tense_needed",
    "past_irregular",
    "past_did_form",
    "past_was_were",
    "plural_form",
    "pronoun_possessive",
    "pronoun_personal",
    "present_cont_form",
    "going_to_form",
    "present_perfect_form",
)


class RuleCatalogError(Exception):
    pass


@lru_cache(maxsize=1)
def get_rule_catalog():
    catalog_path = settings.BASE_DIR / "modules" / "assistant" / "grammar_rules.json"
    try:
        with catalog_path.open(encoding="utf-8") as catalog_file:
            rules = json.load(catalog_file)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuleCatalogError("The grammar rule catalog is unavailable or invalid.") from exc

    if not isinstance(rules, list):
        raise RuleCatalogError("The grammar rule catalog must be a JSON array.")

    catalog = {}
    for rule in rules:
        if not isinstance(rule, dict):
            raise RuleCatalogError("Every grammar rule must be a JSON object.")
        rule_id = rule.get("rule_id")
        if (
            not isinstance(rule_id, str)
            or not rule_id
            or rule_id in catalog
            or not isinstance(rule.get("name"), str)
            or not isinstance(rule.get("levels"), list)
            or not isinstance(rule.get("category"), str)
            or not isinstance(rule.get("human_reviewed"), bool)
        ):
            raise RuleCatalogError("The grammar rule catalog contains an invalid rule.")
        catalog[rule_id] = rule
    return catalog


def _rule_priority(rule_id, target_rule_ids):
    if rule_id in target_rule_ids:
        return (0, 0)
    if rule_id.startswith("to_be_"):
        return (1, 0)
    try:
        return (1, 1 + CRUDE_ERROR_RULE_IDS.index(rule_id))
    except ValueError:
        return (2, 0)


def select_explanations(
    corrections,
    *,
    learner_level,
    target_rule_ids=(),
    previously_explained=(),
    user_message="",
):
    catalog = get_rule_catalog()
    level_limits = {"A1": 1, "A2": 1, "B1": 2, "B2": 2}
    explanation_limit = level_limits.get(learner_level, 0)
    explanation_language = "text_ru" if learner_level in {"A1", "A2"} else "text_en"
    explained_before = set(previously_explained)
    if not isinstance(target_rule_ids, (list, tuple, set, frozenset)):
        target_rule_ids = ()
    target_rule_ids = set(target_rule_ids)

    prepared = []
    eligible = []
    for index, correction in enumerate(corrections):
        rule = catalog.get(correction["rule_id"])
        start = user_message.casefold().find(correction["original"].casefold())
        position = start if start >= 0 else len(user_message) + index
        item = {
            **correction,
            "corrected": correction["correct"],
            "rule_name": rule["name"] if rule else None,
            "category": rule["category"] if rule else "other",
            "display_group": (
                "words_and_spelling"
                if correction["rule_id"] in NON_EXPLAINABLE_RULE_IDS
                else "grammar"
            ),
            "above_level": bool(
                rule
                and correction["rule_id"] not in NON_EXPLAINABLE_RULE_IDS
                and learner_level not in rule["levels"]
            ),
            "explanation_eligible": bool(
                rule
                and rule["human_reviewed"]
                and learner_level in rule["levels"]
                and correction["rule_id"] not in NON_EXPLAINABLE_RULE_IDS
                and rule.get(explanation_language)
            ),
            "explained": False,
            "explanation": None,
        }
        prepared.append((position, item))

        if (
            rule
            and rule["human_reviewed"]
            and learner_level in rule["levels"]
            and rule["rule_id"] not in NON_EXPLAINABLE_RULE_IDS
            and rule.get(explanation_language)
            and rule["rule_id"] not in explained_before
        ):
            priority = _rule_priority(rule["rule_id"], target_rule_ids)
            eligible.append((priority, position, index, rule))

    eligible.sort(key=lambda item: (item[0], item[1]))
    explained_in_turn = set()
    explanation_count = 0
    for _, _, index, rule in eligible:
        if explanation_count >= explanation_limit:
            break
        if rule["rule_id"] in explained_in_turn:
            continue
        prepared[index][1]["explained"] = True
        prepared[index][1]["explanation"] = rule[explanation_language]
        explained_in_turn.add(rule["rule_id"])
        explanation_count += 1

    return [item for _, item in prepared]
