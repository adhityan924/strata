"""A small, explicitly disclosed smoke set over real project manuals."""
from pathlib import Path
from tempfile import TemporaryDirectory

from models import Models
from retrieval import ask, open_store, ranked

CASES = [
    ("How many tokens can a prompt contain?", "256 tokens"),
    ("What does the health endpoint return?", "model name"),
    ("What status code does excess load return?", "429"),
    ("How many active jobs does the scheduler allow?", "four active jobs"),
    ("How much KV memory is retained per token?", "73,728"),
    ("How does the controller choose thrust?", "thrust"),
    ("When can a rollback be approved?", "rollback candidate"),
    ("How long do I bake sourdough?", None),
    ("What is the capital of Japan?", None),
]


CHECK = [
    ("What is the dry mass of the rocket?", "9,000 kg"),
    ("How much force does each side jet produce?", "4 kN"),
    ("How does the solver refine the time of contact?", "binary search"),
    ("Where is the last applied command recorded?", "last row"),
    ("When is a waiting request rejected?", "500 ms"),
    ("Which HTTP status means an unsupported content type?", "415"),
    ("How much weight does the latest observation get?", "25%"),
    ("What is the maximum output token limit?", "96"),
    ("Who owns the decision on a rollback?", "operator"),
    ("Which language is spoken in Argentina?", None),
    ("How many moon missions did Apollo fly?", None),
    ("What is the GPU price per hour?", None),
]


def measure(store, models, cases):
    correct, answerable, quotes = 0, 0, 0
    first = dict.fromkeys(("keyword", "vector", "fusion", "score"), 0)
    for question, target in cases:
        result = ask(store, models, "operator", question)
        answer = result["answer"]
        if target:
            answerable += 1
            candidates = ranked(store.chunks("operator"), question, models)
            for key in first:
                first[key] += target in max(candidates, key=lambda h: h[key])["excerpt"]
            passed = (not result["abstained"] and target in answer and
                      answer in result["hits"][0]["excerpt"])
        else:
            passed = result["abstained"]
        if not result["abstained"]:
            quotes += answer in result["hits"][0]["excerpt"]
        correct += passed
        print("PASS" if passed else "MISS", question, result["ms"], result["mode"], answer[:180], flush=True)
    print(correct, "/", len(cases), "Exact source matches", quotes)
    print("First passage with expected phrase in top 20 candidates", first, "out of", answerable)


if __name__ == "__main__":
    models = Models()
    with TemporaryDirectory() as directory:
        store = open_store(Path(directory)/"index.json", models)
        for group in (CASES, CHECK):
            measure(store, models, group)
