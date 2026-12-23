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