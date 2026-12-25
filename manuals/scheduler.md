## What the decoder owns

[decoder.py](decoder.py) reads the weights from [the pinned public Hugging Face checkpoint](https://huggingface.co/openai-community/gpt2/tree/607a30d783dfa663caf39e06633721c8d4cfcd7e) using safetensors. It uses the supplied byte-pair tokenizer. The serving path implements 12 pre-normalized transformer blocks, position and token embeddings, attention projections, a four-times wider feedforward block with approximate GELU, residual connections and a tied output head. PyTorch supplies tensor operations and scaled dot-product attention. Transformers is the independent generation reference in tests.

A request starts with the prompt. Processing that prompt is called prefill. Its final logits predict the first generated token. Each decode step consumes the previous prediction and emits the next. The engine uses greedy selection and stops at the token cap or the end-of-text token. Partial prompt chunks never emit predictions.

The decoder concatenates token rows across requests for dense projections and feedforward layers. It splits them for separate attention operations, so there is no padding, cross-request attention or shared causal mask. At a chunk boundary, position indices continue from the prefix length. A query sees all prefix tokens and only its own or earlier rows in its new chunk.

Every request owns its keys and values for each layer. With 12 layers, two tensors, 12 heads, 64 channels and four bytes per float, the retained payload is 73,728 bytes per consumed token. A step copies the old prefix to an extended tensor. This avoids recomputing past projections but carries a copy cost. The UI shows payload at the end of the model call, before removing finished jobs. Temporary tensors, model weights and allocator overhead are extra. There is no paging or prefix sharing.

## Policy decisions

[engine.py](engine.py) limits work to four active jobs and 16 waiting jobs. Each step reserves one token per ongoing decode. Prompt work uses the space left. The two unchunked policies report the actual number of input tokens as their step budget.

| Policy | When a slot opens | Prompt work |
| --- | --- | --- |
| Static | Wait for the entire cohort to finish | Full prompt |
| Continuous | Admit at the next step | Full prompt |
| Chunked | Admit as soon as budget allows | At most 32 tokens total including decodes |
| Adaptive | Admit earliest first-token deadlines when budget allows | Vary the cap with queue depth, remaining time and measured cost |

Adaptive starts with a 10 ms decode cost and 0.5 ms per prompt token. A moving average gives the latest observation 25% weight. Pure decode steps update the first estimate. Steps with at least eight prompt tokens update the second after subtracting the estimated decode cost. A floor of 0.01 ms per prompt token limits division by very small estimates.

The next decode deadline is the last output time plus 80 ms. The scheduler uses 80% of the time left before the earliest such deadline, subtracts the estimated decode cost and fits as many prompt tokens as the estimate allows. When no stream is decoding it uses 160 ms of slack and guarantees at least one prompt token. The total cap starts at 64 tokens with ongoing decodes or 128 otherwise. Each waiting job adds 16, up to 192. Queue pressure can therefore increase batch size while limited time still reduces it.

A waiting request is rejected if even the estimated decode cost would push its first token past 500 ms. Every request has the same first-token target, so earliest deadline usually means arrival order. Admitted jobs can still miss deadlines. These are heuristics, with no service guarantee.
