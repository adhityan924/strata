# Strata

[Compare chunking and retrieval](https://adhityan924.github.io/#case/strata) | [Measured results](RESULTS.md)

**Can you still trust an answer after its source changes?** I built a retrieval-augmented generation workbench for inspecting the exact lines behind a claim. You can change a manual, revoke access or remove it and see how those actions affect the answer.

![A local answer with its matching passage, revision and line numbers](docs/cache.jpg)

## Start with one question

1. As **Operator**, ask **How much KV memory is retained per token?** Follow the citation to the scheduling manual. Inspect the keyword, embedding and reranking scores.
2. Switch to **Reader**. The operator-only manual disappears. Check whether the system declines to answer.
3. Restore Operator access. Update a document and inspect the revision number, line ranges and reused embeddings. An old revision cannot silently replace a newer one.
4. Ask **What is the GPU price per hour?** There is no price in the manuals. Withholding an unsupported answer is a successful outcome.

## Follow the pipeline

| Stage | How it works | Why it matters |
| --- | --- | --- |
| [Ingestion](store.py) | Normalize text, mask common sensitive patterns and split by document structure | Keep source line numbers and avoid indexing raw matches |
| [Retrieval](retrieval.py) | Filter by role, combine BM25 with MiniLM vectors and fuse ranks | Match literal identifiers and differently worded questions |
| [Reranking](models.py) | An MS MARCO cross-encoder scores question and passage together | Inspect why the first passage won |
| [Answer verification](retrieval.py) | Check Qwen's proposed text against evidence, fall back to a source sentence or abstain | Give the reader a claim they can verify |

## Check the result yourself

Run `.venv/bin/python evaluate.py`. The recorded run passed all 9 development questions and 12 additional checks. Sixteen answers matched their source and five questions required abstention. These are small, disclosed checks over four manuals. They cannot establish reliability on a new corpus. [Inspect the questions](evaluate.py).

## Run on a trusted computer

Use Python 3.13, uv and curl. The commands below are for a Unix shell in the repository root. The first setup downloads three pinned Hugging Face checkpoints (about 1.18 GB). Inference runs on your CPU. No paid API, access token or sibling repository is required.

```sh
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python fetch.py
.venv/bin/python -m unittest discover -v
.venv/bin/python server.py
```

Open [Strata](http://127.0.0.1:3013/). Stop with Control-C. The role selector demonstrates filtering on a single trusted machine. It is not authentication. Local changes persist in `data/`. Use public material only. Pattern masking can miss private information.

[Walkthrough and API](GUIDE.md) · [Architecture](DESIGN.md) · [Results and limitations](RESULTS.md)


## Compare chunking and retrieval

Run `.venv/bin/python compare.py` with the verified model files present. This offline experiment uses only the four bundled manuals. It prints top-passage hit counts on the 16 answerable evaluation questions. It never reads a saved user index. [Results](comparison.json) include the number of passages and the misses for each approach.

The experiment compares 40-word windows, 40-word windows with 10 words repeated and the section-aware parser. Windows use the document title for context. Structured passages use their section heading. Keyword and vector scores use the full collection. The cross-encoder reads the top 20 fused candidates. A hit means the expected phrase occurs in the first excerpt after whitespace normalization. Larger passages have more room for a match. This test measures evidence location. For answer verification and refusal checks, see evaluate.py.
