## API

`GET /api/health` returns the model name, active and waiting counts, and process totals for completed, rejected, cancelled and failed jobs. Use the exact loopback address below while the server is running.

```sh
curl -N http://127.0.0.1:3012/api/generate -H 'Content-Type: application/json' -d '{"prompt":"At the edge of the forest","max_tokens":16}'
```

`POST /api/generate` requires a nonblank prompt of at most 256 tokens and an integer output limit from 1 through 96. Each line has cumulative generated text, token count and elapsed server milliseconds. Replace the displayed text on each update. The last line has done, reason, count and ms. An end-of-text token contributes to the count but adds no visible text.

The server rejects malformed JSON or invalid fields (400), cross-origin calls (403), oversized input (413), unsupported content types (415) and excess load (429 with Retry-After). Model failure and timeouts return 503 or 504 before output begins. After streaming starts, check for a final error line. A dropped connection can take another write to detect.
