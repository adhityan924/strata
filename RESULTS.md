# Local retrieval evaluation

The current pipeline passed 9 of 9 development cases and 12 of 12 additional questions. Reproduce these checks with `.venv/bin/python evaluate.py`. These questions come from the same small set of manuals used to develop the system.

## Earlier evaluation before sentence verification

The four manuals produced 21 passages. [evaluate.py](evaluate.py) checks a phrase in the returned answer and requires the answer to occur verbatim in the top passage. An unsupported question only passes if the system abstains. The script uses a temporary index. The scores measure this small corpus and specific questions only.

| Set | Answerable | Correct answers | Correct abstentions | Total passed |
| --- | ---: | ---: | ---: | ---: |
| Development | 7 | 7 | 2 of 2 | 9 of 9 |
| Additional checks | 9 | 8 | 3 of 3 | 11 of 12 |

The original zero-logit cutoff missed three development questions. The revised cutoff accepted those three. On the additional set the right passage ranked first for the weight of the latest observation, but the system still abstained. The documented answer is 25%. The threshold was left unchanged after this result.

| Top passage contains the expected phrase | Keyword | Vector | Fusion | Cross-encoder |
| --- | ---: | ---: | ---: | ---: |
| Development, 7 answerable | 5 | 5 | 6 | 7 |
| Additional, 9 answerable | 8 | 6 | 9 | 9 |

These comparisons use the same 20 fused candidates. Across both sets six answers used checked Qwen output and nine used the extractive fallback. All 15 appeared in their cited passage. A substring check does not establish full semantic correctness. The five unsupported prompts are a limited refusal test.

The 13 automated tests cover storage, masking, access change during generation, model failure, conflicting numbers, version replacement, reindexing and deletion. Browser checks included a live question, answer citation, score inspection, role change, addition and revision of an actual Relay benchmark excerpt, reuse of one unchanged chunk, removal, restart and the 390-pixel layout.

## Walkthrough regression

The initial results above predate the sentence check. The updated evaluator passed 9/9 development and 12/12 additional cases. All 16 supported answers appeared in the top passage, and five unsupported questions were declined. Top-passage counts were unchanged. The previous observation-weight miss now returns the exact 25% sentence. This is a regression set used during development, not an independent estimate of future accuracy. The single-token memory paraphrase is covered separately in the 15-test suite.
