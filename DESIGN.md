# Strata design

A reader should be able to verify a claim without losing their place. Pair a quiet question workspace with a typeset source, highlighted lines, precise revision and a collapsible ranking view. Follow the portfolio UI brief and Relay's compact type and controls. Separate library management from reading. Roles illustrate visibility on a trusted local computer.

```mermaid
flowchart LR
  M[Markdown or plain text] --> S[Normalize and mask]
  S --> C[Section chunks with line ranges]
  C --> E[Reuse or compute embeddings]
  E --> V[Atomic version check and publish]
  V --> A[Active documents visible to role]
  Q[Question] --> H[Keyword and vector ranking]
  A --> H
  H --> F[Rank fusion and reranking]
  F --> G[Grounded answer or abstention]
  G --> R[Version checked citation reader]
```

## Ingestion and publication

The first launch stages all four manuals in a temporary directory. It only publishes a complete index. Later changes use one write per document. The store normalizes Unicode and newlines, masks common email addresses, phone numbers and credential patterns, then splits at pages, Markdown headings and paragraphs. Long passages split at 750 characters. Form feeds separate pages. Line numbers refer to the masked document. Table continuations include the header in the embedding context.

The document fingerprint covers title, access and masked text. Reuse is scoped to one document and includes the section, header, masked passage, parser version and embedding checkpoint. An edit reuses matching vectors and recomputes citation positions. A late writer cannot replace a newer snapshot. The store flushes a new file then atomically replaces the index. Deleted keys keep a tombstone. The current store keeps only active revisions. UI tabs notify each other on edits. Refresh after direct API changes. A reader can retain information they already saw.

## Query path

1. Filter documents by audience. Mask the query. Compute BM25 and cosine similarity over visible chunks. MiniLM uses mean pooling with the attention mask and normalized 384-dimensional vectors. Input is limited to 256 wordpieces.
2. Take up to 50 candidates from each list. Add 1 / (60 + rank) for each position, skipping zero keyword scores. Score the best 20 fused candidates with a cross-encoder. Return up to five.
3. Require a passage logit of at least −2 and a cosine of 0.2. If the logit is nonnegative but the cosine is low, check the best sentence separately. Only that exact sentence can pass, with a nonnegative sentence logit and a sentence cosine of at least 0.2. Flag passages with identical wording and different numeric values. This narrow conflict check misses paraphrases.
4. Ask Qwen to return a sentence from the first passage. Verify it against the source. When the output cannot be verified, rerank individual source sentences and return an extract with a fallback label. Recheck the active snapshot before and after generation. No model can invoke a tool through text in a manual.

This is a local, single-process reference implementation. The snapshot is rewritten on changes, and vector search scans the permitted passages. It favors inspection on small collections. It has no distributed indexing, PDF layout extraction, enterprise access control, automated synchronization, durable history or secure disk erasure. Masking is best effort. A quote can be accurate and still fail to answer the question.

## Verifying a claim

The reader places the exact answer in gold inside the surrounding cited passage. The passage list also offers previews of alternative sources. Returning to the citation restores the first passage. With focus in the document, use the left and right arrow keys to change passages. The ranking diagram compares the fusion position with the cross-encoder order among the five displayed passages only. Lines connect the same passage across both columns. A source label opens that passage. Raw scores appear below the diagram.

The cut-paper ridges echo the layers in the Strata mark. A warm paper surface separates the source from the search column. The gold citation and matching highlighter draw the reader to the verified quote. Changing passages leaves native scrolling and keyboard navigation intact. Reduced motion skips the landscape, quote and rank transitions.

## Dashboard interaction

The reader uses warm page edges and a folded bookmark. Focusing a question shifts the foreground ridge slightly. The selected source number and the active workspace use the same ink green. The highlight and exact line range remain the location cues.

## Interaction study

Keep the warm paper and forest ink. A page-turn reveals the new source on a change of passage. Never copy the previous page or keep revoked text in an outgoing layer. Use native controls and existing local artwork. Restart from the latest selection when interrupted. Reduced motion goes directly to the final state. Stack the desktop instruments on narrow screens and keep native scrolling.
