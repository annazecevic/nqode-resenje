"""Tests for the rules. They run without AI: python -m pytest"""
import pytest

from extractor import Facts, LineItem
from loader import Claim
from policy import decide, load_policy

POLICY = load_policy("data/policy.json")


def make_item(amount, category, **changes):
    values = {
        "description": "Item", "amount": amount, "category": category,
        "is_alcohol": False, "is_personal": False, "nights": 0,
        "transport_type": "none",
    }
    return LineItem(**(values | changes))


def decision_for(*items, claimed=None, description="Work expense", duplicates=(), **changes):
    total = sum(item.amount for item in items)
    values = {
        "vendor": "Shop", "document_number": "1", "currency": "EUR", "total": total,
        "line_items": items, "is_client_meal": False, "client_name": "",
        "purpose": "CLEAR", "purpose_reason": "It fits.",
    }
    claim = Claim("1", "Ana", total if claimed is None else claimed, description, "a.pdf")
    return decide(claim, Facts(**(values | changes)), POLICY, duplicates).decision


@pytest.mark.parametrize("item, expected", [
    (make_item(30.00, "meal"), "APPROVED"),
    (make_item(30.01, "meal"), "REJECTED"),
    (make_item(200.00, "equipment"), "APPROVED"),
    (make_item(200.01, "software"), "MANUAL_REVIEW"),
    (make_item(360.00, "accommodation", nights=3), "APPROVED"),
    (make_item(300.00, "accommodation", nights=2), "REJECTED"),
    (make_item(-20.00, "equipment"), "MANUAL_REVIEW"),
    (make_item(10.00, "meal", is_alcohol=True), "REJECTED"),
    (make_item(10.00, "equipment", is_personal=True), "REJECTED"),
])
def test_single_item(item, expected):
    assert decision_for(item) == expected


def test_client_meal_needs_the_client_name():
    meal = make_item(80.00, "meal")
    named = {"description": "Lunch with client, Beta Ltd", "client_name": "Beta Ltd"}
    assert decision_for(meal, is_client_meal=True, **named) == "APPROVED"
    assert decision_for(meal, is_client_meal=True) == "MANUAL_REVIEW"


def test_hotel_limit_ignores_dinner_and_parking():
    assert decision_for(
        make_item(110.00, "accommodation", nights=1),
        make_item(20.00, "meal"),
        make_item(10.00, "transport", transport_type="other"),
    ) == "APPROVED"


def test_different_amount_goes_to_a_person():
    bus = make_item(10.00, "transport", transport_type="public")
    assert decision_for(bus, claimed=30.00) == "MANUAL_REVIEW"


def test_duplicate_goes_to_a_person():
    assert decision_for(make_item(18.00, "meal"), duplicates=["23"]) == "MANUAL_REVIEW"


def test_taxi_needs_a_business_purpose_but_public_transport_does_not():
    taxi = make_item(12.00, "transport", transport_type="taxi")
    bus = make_item(12.00, "transport", transport_type="public")
    assert decision_for(taxi, purpose="UNCLEAR") == "MANUAL_REVIEW"
    assert decision_for(bus, purpose="UNCLEAR") == "APPROVED"