# Expense claims

This program goes through employee expense claims and the PDF receipts attached to them.
For each claim it writes a category, the amount in EUR, a decision (`APPROVED`, `REJECTED`
or `MANUAL_REVIEW`) and a short reason to `results.csv`.

## Running it

You need Python 3.10+ and a free Gemini API key from https://aistudio.google.com/api-keys.

```
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Put your key in `.env`, then run:

```
python main.py
```

It takes about 4 minutes because it waits between requests. To run the tests (no key
needed): `python -m pytest`

There is also a small page for looking through the results. It only reads `results.csv`:

```
streamlit run app.py
```

## Model

I used Gemini Flash-Lite (`gemini-flash-lite-latest`). It's free, 40 documents fit easily
into the daily limit, and the receipts are short, so I didn't need a bigger model.

## How it works

I split the work between the AI and normal code.

The AI reads the receipt and the employee's description and answers questions about them:
what was bought, is there alcohol, how many nights, does the receipt fit the description.
It doesn't know the limits and it doesn't make the decision.

The decision is made in `policy.py`, with plain rules. I did it this way because 95 is
always more than 80 and I don't want a model to have an opinion about that. It's also
easier to see why a claim was rejected.

- `loader.py` reads the CSV and the PDFs
- `extractor.py` talks to Gemini
- `policy.py` has the rules, and the limits are in `data/policy.json`
- `main.py` connects everything and finds duplicate documents
- `app.py` shows the results in the browser

If Gemini is busy, the program waits and tries again. If it still doesn't work, the claim
goes to manual review and the program continues. Answers are saved in `.cache/`, so running
it again doesn't use up the daily limit.

## Decisions that weren't obvious

The policy doesn't say what to do in every case, so I used this: if the receipt proves that
a rule is broken, it's `REJECTED`. If something is missing or doesn't match, it's
`MANUAL_REVIEW`, because someone should ask the employee first.

- **Claim 13:** the claim says 30 EUR, the bus ticket says 10 EUR. It could be a typo or a
  missing return ticket, so I send it to review.
- **Claim 17:** the hotel invoice is 140 EUR, but the room is 110 EUR and the rest is
  dinner and parking. The limit is for the room, so it's approved.
- **Claim 33:** a taxi to a "business meeting" on Saturday at 03:10. The first version of my
  prompt accepted this. I changed it so the model has to write down the evidence before it
  gives an answer, and now it goes to review.
- **Duplicates:** both claims go to review, since I can't know which one is the right one.

## What doesn't work well yet

- Whether something has a business purpose is still the model's judgment, so it can be wrong.
- Duplicates are found only when the text of the document is exactly the same.
- Scanned PDFs and other currencies just go to manual review.

With more time I would add reading of scanned documents, compare duplicates by seller and
document number, and let the reviewer save the final decision on the results page.

## Checking that a change didn't break anything (bonus)

The rules have tests. For the prompt and the model, I would keep a set of claims with the
correct answers, starting with these 40, and run it after every change. The worst mistake is
approving something that shouldn't be approved, so that would stop the change. I would
look at the other differences by hand. I would also run it a few times, because the model
can answer differently, and use a fixed model version instead of `latest`.

## AI tools

I used Claude while building this. It wrote most of the code, and I put it together step by
step, ran every part and checked the output.