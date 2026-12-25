"""Isolate passage boundaries and ranking using only the public manuals."""
import json
from evaluate import CASES, CHECK
from models import Models
from retrieval import MANUALS, TITLES, bm25, ranked
from store import mask, passages


def windows(text, width, overlap):
    if not 0 <= overlap < width:
        raise ValueError("Overlap must be smaller than the window")
    words = text.split()
    for start in range(0, len(words), width - overlap):
        yield " ".join(words[start:start + width])
        if start + width >= len(words):
            break


def corpus(width=None, overlap=0):
    for key, title in TITLES.items():
        text = mask((MANUALS / (key + ".md")).read_text())
        if width:
            for excerpt in windows(text, width, overlap):
                yield {"section": title, "excerpt": excerpt}
        else:
            for part, _ in passages(text, title):
                yield part


def measure(models, chunks):
    texts = [p["section"] + "\n" + p["excerpt"] for p in chunks]
    vectors = models.embed(texts)
    for i, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
        chunk["position"] = i
        chunk["embedding"] = vector
    misses = {key: [] for key in ("keyword", "vector", "fusion", "reranked")}
    questions = [(q, a) for q, a in CASES + CHECK if a]
    for question, target in questions:
        candidates = ranked([dict(p) for p in chunks], question, models)
        query = models.embed([question])[0]
        dense = [sum(x*y for x,y in zip(query, v, strict=True)) for v in vectors]
        lexical = list(bm25(question, texts))
        top = {"keyword": chunks[lexical.index(max(lexical))] if max(lexical)>0 else None,
               "vector": chunks[dense.index(max(dense))],
               "fusion": max(candidates, key=lambda p:(p["fusion"], -p["position"])),
               "reranked": candidates[0]}
        for method, hit in top.items():
            if not hit or target not in " ".join(hit["excerpt"].split()):
                misses[method].append(question)
    return {"passages":len(chunks), "questions":len(questions),
            "hits":{k:len(questions)-len(v) for k,v in misses.items()}, "misses":misses}


if __name__ == "__main__":
    models = Models()
    runs = {name:measure(models, list(corpus(*args))) for name, args in
            [("fixed_40",(40,)), ("overlap_40_10",(40,10)), ("sections",())]}
    print(json.dumps(runs, indent=2))
