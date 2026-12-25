# Strata

Ask a question about a local project manual, inspect the supporting passage and see which revision is active. Operate on a trusted machine. Do not import unredacted private material.

Run from this directory with the environment in [Setup](README.md). Use `.venv/bin/python -m unittest discover -v` for tests. Serve with `.venv/bin/python server.py`. Open [Strata](http://127.0.0.1:3013/). Use Control-C to stop.

See the [design](DESIGN.md).

Before first launch run `.venv/bin/python fetch.py` to fetch the pinned public model files (about 1.18 GB). The application reads them locally. No dependency installation is needed after following the README.

For a small retrieval comparison over the bundled manuals, run `.venv/bin/python evaluate.py` with the model files present. It uses a temporary copy of the index.

![Question about cache usage with an exact citation](docs/cache.jpg)

## Demo

1. Ask **How much KV memory is retained per token?** as Operator. The citation opens the scheduling manual. Select another passage or [inspect the scores](docs/ranking.jpg).
2. Switch to Reader. The operator-only manual disappears. The answer should abstain. This demonstrates a filter in a local workbench. Anyone with access to the machine can switch roles.
3. Choose **Library** and **Add document**. Paste redacted Markdown or select a local UTF-8 text file. Publish, then edit only one paragraph. The footer shows how many chunks reused an existing vector. Change the audience without editing the text and recheck both roles.
4. Try **What is the GPU price per hour?** There is no price in the manuals. Delete only documents you intend to remove. The key stays retired and the active index discards the text and embeddings.
5. See [measured retrieval results](RESULTS.md), the [desktop view](docs/answer.jpg) and [phone layout](docs/mobile.jpg).

## Local API

Use the exact loopback origin. Send JSON for writes. All changes are local, including the button labelled Publish revision.

| Route | Input | Result |
| --- | --- | --- |
| GET /api/library?role=reader | Reader or operator | Visible masked documents and model names |
| POST /api/ask | role, question | Answer or refusal, mode, duration and up to five permitted passages with scores and locations |
| POST /api/document | key, title, text, access, expected | New active version and counts. Set expected to zero on creation and to the last version on update. |
| POST /api/delete | key, expected | Discard active data and retire the key |
| POST /api/plan | done, queued, failed, rejected | Suggested diagnostic name for Incident Assistant to validate |
| POST /api/runbook | tool | Cited evidence from the unmodified shared Relay API guide only |

A stale edit returns 409. Refresh before retrying. Invalid fields return 400. Excess work returns 429. A local model or storage failure can return 503. Keep the app on loopback, with a single server process per index. It has no login, remote connectors or authenticated tenant boundary. Only import data suitable for every person using this computer.

## Sources

The included manuals are excerpts from Relay's API and scheduling documentation, the Downrange flight model and the incident review rules. Each gets one initial revision. References to linked files inside the excerpts are text only. See the [font license](web/geist.LICENSE.txt) and model sources in [fetch.py](fetch.py).

**Inspect scores** compares the order of the displayed passages before and after reranking. Select a source name on the right of the chart to read it. Use the left and right arrow keys in the document to step between passages. Gold marks the answer within its surrounding context.

For questions about KV memory use for a single token, search normalizes common phrasings to the manual’s per-token wording. The answer still uses the original question, visible documents, support thresholds and a verbatim quote.

[Verified memory answer](docs/strata-followup.jpg)
