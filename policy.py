"""The expense policy as plain rules. No AI here: same facts, same decision."""
import json
from collections import defaultdict
from dataclasses import dataclass

APPROVED = "APPROVED"
REJECTED = "REJECTED"
MANUAL_REVIEW = "MANUAL_REVIEW"


@dataclass
class Result:
    category: str
    amount_eur: float
    decision: str
    reasoning: str


def load_policy(path):
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def main_category(facts):
    """The category with the largest total amount on the document."""
    totals = defaultdict(float)
    for item in facts.line_items:
        totals[item.category] += abs(item.amount)
    return max(totals, key=totals.get) if totals else "other"


def decide(claim, facts, policy, duplicate_ids=()):
    category = main_category(facts)
    total = round(facts.total, 2)

    # Cases that the policy always sends to a person.
    if total < 0:
        return Result(category, total, MANUAL_REVIEW, (
            f"This is a credit note for {total:.2f} EUR. "
            "Check which earlier claim it refers to and that the refund is booked."
        ))
    if duplicate_ids:
        return Result(category, total, MANUAL_REVIEW, (
            f"The same document is also attached to claim {', '.join(duplicate_ids)}. "
            "Check which claim is valid and that it is paid only once."
        ))

    violations = []  # the document proves that a rule is broken
    questions = []   # something is missing or does not match
    check_amounts(claim, facts, total, questions)
    check_forbidden_items(facts, total, violations, questions)

    if violations:
        return Result(category, total, REJECTED, " ".join(violations[:2]))
    if questions:
        return Result(category, total, MANUAL_REVIEW, " ".join(questions[:2]))
    return Result(category, total, APPROVED, "No problems found.")


def sum_amounts(items):
    return round(sum(item.amount for item in items), 2)


def check_amounts(claim, facts, total, questions):
    if facts.currency.upper() != "EUR":
        questions.append(
            f"The document is in {facts.currency}, not EUR. Check the exchange rate."
        )
    elif total != round(claim.amount_eur, 2):
        questions.append(
            f"The claim is for {claim.amount_eur:.2f} EUR but the document shows "
            f"{total:.2f} EUR. Check with {claim.employee} which amount is correct."
        )
    if abs(sum_amounts(facts.line_items) - total) > 0.01:
        questions.append(
            "The line items do not add up to the total. "
            "Check the amounts on the document."
        )


def check_forbidden_items(facts, total, violations, questions):
    alcohol = [item for item in facts.line_items if item.is_alcohol]
    personal = [item for item in facts.line_items if item.is_personal]
    for name, items in (("alcohol", alcohol), ("personal items", personal)):
        if not items:
            continue
        names = ", ".join(item.description for item in items)
        if sum_amounts(items) >= total:
            violations.append(
                f"The document contains only {name} ({names}), "
                "which the policy does not reimburse."
            )
        else:
            questions.append(
                f"The document includes {name} ({names}), which is not reimbursed. "
                "Check whether to pay only the remaining amount."
            )