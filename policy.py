"""The expense policy as plain rules. No AI here: same facts, same decision."""
import json
from collections import defaultdict
from dataclasses import dataclass

APPROVED = "APPROVED"
REJECTED = "REJECTED"
MANUAL_REVIEW = "MANUAL_REVIEW"

PURCHASES = ("equipment", "software", "services")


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
    limits = policy["limits_eur"]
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
    check_meal(claim, facts, limits, violations, questions)
    check_accommodation(facts, limits, violations, questions)
    check_purchases(facts, limits, questions)
    check_purpose(claim, facts, category, questions)

    if violations:
        return Result(category, total, REJECTED, " ".join(violations[:2]))
    if questions:
        return Result(category, total, MANUAL_REVIEW, " ".join(questions[:2]))
    return Result(category, total, APPROVED, approval_text(facts, category, total, limits))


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


def check_meal(claim, facts, limits, violations, questions):
    cost = sum_amounts([item for item in facts.line_items if item.category == "meal"])
    # The name must really be in the claim, so the AI cannot make one up.
    client = facts.client_name.strip()
    client_is_named = client != "" and client.lower() in claim.description.lower()

    if facts.is_client_meal and client_is_named:
        if cost > limits["client_meal"]:
            violations.append(
                f"The meal with client {client} costs {cost:.2f} EUR, over the "
                f"{limits['client_meal']:.2f} EUR limit for client meals."
            )
    elif facts.is_client_meal and limits["meal"] < cost <= limits["client_meal"]:
        questions.append(
            f"The {cost:.2f} EUR client meal does not state the client's name. "
            "Check who the client was."
        )
    elif cost > limits["meal"]:
        violations.append(
            f"The meal costs {cost:.2f} EUR, over the {limits['meal']:.2f} EUR limit."
        )


def check_accommodation(facts, limits, violations, questions):
    limit = limits["accommodation_per_night"]
    rooms = [item for item in facts.line_items if item.category == "accommodation"]
    if any(room.nights < 1 for room in rooms):
        questions.append(
            "The number of nights is not stated. Check the price per night."
        )
        return
    highest_price = max((room.amount / room.nights for room in rooms), default=0)
    if highest_price > limit:
        violations.append(
            f"The accommodation costs {highest_price:.2f} EUR per night, "
            f"over the {limit:.2f} EUR limit."
        )


def check_purchases(facts, limits, questions):
    limit = limits["purchase_without_review"]
    cost = sum_amounts([item for item in facts.line_items if item.category in PURCHASES])
    if cost > limit:
        questions.append(
            f"The purchase of {cost:.2f} EUR is over the {limit:.2f} EUR limit for "
            "automatic approval. Check that it was needed and agreed in advance."
        )


def check_purpose(claim, facts, category, questions):
    only_public_transport = bool(facts.line_items) and all(
        item.transport_type == "public" for item in facts.line_items
    )
    if facts.purpose == "CONTRADICTED":
        questions.append(
            f"{facts.purpose_reason.strip().rstrip('.')}. "
            f"Check the business purpose with {claim.employee}."
        )
    elif facts.purpose == "UNCLEAR" and not only_public_transport:
        questions.append(
            f"The business purpose is not clear from '{claim.description}'. "
            f"Check with {claim.employee} what was bought and why."
        )
    elif category == "other":
        questions.append(
            "The policy has no rule for this type of expense. "
            "Check whether it can be reimbursed."
        )


def approval_text(facts, category, total, limits):
    if category == "meal" and facts.is_client_meal and facts.client_name:
        reason = (
            f"The meal with client {facts.client_name} is within the "
            f"{limits['client_meal']:.2f} EUR limit"
        )
    elif category == "meal":
        reason = f"The meal is within the {limits['meal']:.2f} EUR limit"
    elif category == "accommodation":
        reason = (
            "The price per night is within the "
            f"{limits['accommodation_per_night']:.2f} EUR limit"
        )
    elif any(item.transport_type == "taxi" for item in facts.line_items):
        reason = "The taxi ride has a clear business purpose"
    elif category == "transport":
        reason = "Public transport is always approved"
    else:
        reason = (
            f"The purchase ({category}) has a clear business purpose and is within the "
            f"{limits['purchase_without_review']:.2f} EUR limit"
        )
    return f"{reason}. The claimed amount matches the document ({total:.2f} EUR)."