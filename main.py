"""Runs the whole pipeline: python main.py"""
import csv
import sys
from collections import Counter, defaultdict

from dotenv import load_dotenv

from extractor import AIConfigurationError, AIUnavailable, create_extractor
from loader import load_claims, read_document
from policy import MANUAL_REVIEW, Result, decide, load_policy

CLAIMS_FILE = "data/claims.csv"
DOCUMENTS_DIR = "data/documents"
POLICY_FILE = "data/policy.json"
RESULTS_FILE = "results.csv"
MAX_FAILURES_IN_A_ROW = 2


def read_all(claims):
    texts = {}
    for claim in claims:
        try:
            texts[claim.id] = read_document(f"{DOCUMENTS_DIR}/{claim.document}")
        except Exception as error:  # a broken PDF must not stop the other claims
            print(f"Cannot read {claim.document}: {error}")
    return texts


def find_duplicates(claims, texts):
    """Maps a claim id to the ids of other claims with the same document text."""
    ids_by_text = defaultdict(list)
    for claim in claims:
        if texts.get(claim.id):
            ids_by_text[" ".join(texts[claim.id].split())].append(claim.id)
    return {
        claim_id: [other for other in ids if other != claim_id]
        for ids in ids_by_text.values() for claim_id in ids
    }


def not_processed(claim, problem):
    """A claim is never lost: if a step fails, a person gets it."""
    return Result("other", claim.amount_eur, MANUAL_REVIEW, (
        f"The claim was not processed automatically ({problem}). "
        "Check the document by hand; the amount shown is the claimed one."
    ))


def process(claims, texts, policy, extractor):
    duplicates = find_duplicates(claims, texts)
    results, failures = [], 0
    for claim in claims:
        if not texts.get(claim.id):
            result = not_processed(claim, "the PDF has no readable text")
        elif failures >= MAX_FAILURES_IN_A_ROW:
            result = not_processed(claim, "the AI service is unavailable")
        else:
            try:
                facts = extractor.extract(claim.description, texts[claim.id])
                result = decide(claim, facts, policy, duplicates.get(claim.id, []))
                failures = 0
            except AIUnavailable as error:
                failures += 1
                result = not_processed(claim, f"the AI service failed: {error}")
        print(f"{claim.id:>3}  {result.category:<14}{result.amount_eur:>8.2f}  "
              f"{result.decision:<14}{result.reasoning}")
        results.append((claim.id, result))
    return results


def save_results(path, results):
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "category", "amount_eur", "decision", "reasoning"])
        for claim_id, result in results:
            writer.writerow([
                claim_id, result.category, f"{result.amount_eur:.2f}",
                result.decision, result.reasoning,
            ])


def main():
    load_dotenv()
    claims = load_claims(CLAIMS_FILE)
    policy = load_policy(POLICY_FILE)
    try:
        results = process(claims, read_all(claims), policy, create_extractor())
    except AIConfigurationError as error:
        sys.exit(f"The AI service refused the request. {error}")
    save_results(RESULTS_FILE, results)
    print(f"\nSaved {len(results)} results to {RESULTS_FILE}:",
          dict(Counter(result.decision for _, result in results)))


if __name__ == "__main__":
    main()