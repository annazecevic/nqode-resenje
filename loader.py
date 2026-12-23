"""Loads the claims and the text of the attached PDF documents."""
import csv
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader


@dataclass
class Claim:
    id: str
    employee: str
    amount_eur: float
    description: str
    document: str


def load_claims(path):
    with open(path, newline="", encoding="utf-8-sig") as file:
        return [
            Claim(
                id=row["id"],
                employee=row["employee"],
                amount_eur=float(row["amount_eur"]),
                description=row["description"],
                document=row["document"],
            )
            for row in csv.DictReader(file)
        ]


def read_document(path):
    """Returns the whole text of a PDF file."""
    reader = PdfReader(Path(path))
    return "\n".join(page.extract_text() for page in reader.pages).strip()


if __name__ == "__main__":
    claims = load_claims("data/claims.csv")
    for claim in claims:
        text = read_document(f"data/documents/{claim.document}")
        print(claim.id, claim.document, len(text), "characters")
    print("Loaded", len(claims), "claims")
