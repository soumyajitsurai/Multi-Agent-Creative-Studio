# Creative Studio: testing

Dec 16, 2026 · @Soumyajit Surai

The suite checks the running app with fakes. It does not call OpenAI, Tavily, Blob, or Notion. Three live campaigns were also run by hand. The business targets in the BRD are not measured here.

## How to run

From the project folder, the folder that contains `common/` and `tests/`:

```bash
env -u OPENAI_API_KEY python -m pytest -q
```

Do not run pytest from inside `tests/`. Unsetting `OPENAI_API_KEY` keeps a test from calling the model if a fake is missing.

## What stands in for the outside systems

| Real call | What the test uses |
| --- | --- |
| Chat model | A fake chat client that returns a fixed string |
| Tavily | A fake HTTP response, including an HTTP 500 |
| OpenAI images | A fake image client that returns PNG bytes |
| Vercel Blob | A fake upload that returns a public URL |
| Notion | A fake HTTP client |
| Specialist call | A fake A2A client that returns one JSON object |

A timeout test does not sleep. The pause is replaced so the retry path runs immediately.

## Checks

### Health and auth

- `GET /health` returns `{"status": "ok"}`.
- Agent cards at `/a2a/<name>/.well-known/agent-card.json` open without a token.
- The app refuses to start when `AGENT_TOKEN` is empty.
- A POST to an agent or to `/mcp` without the bearer token returns 401. The same POST with the token returns that agent's JSON.
- A wrong passcode is refused and sets no cookie. A right passcode sets an httpOnly cookie named `passcode`.
- `GET` or `POST` `/api/runs` without that cookie returns 401.

### Verdict

- A verdict object passes, including one inside a JSON fence.
- A missing field, an unknown verdict, a score outside 1 to 5, and plain text fail.
- `APPROVED` paired with a redo other than `none` fails.
- A score of 0 is stored as 1.
- Feedback sent as notes is joined into one sentence.
- `copy`, `image`, `both`, and `none` are accepted in any case.

### Critic

- A fenced verdict passes, and the prompt includes banned words, tone, and whether the captions are on topic.
- A missing field is not treated as approval.
- Plain text is reported as "The critic reply is not valid JSON."
- A score of 0 with feedback notes still passes.
- A revision that skips the redo, and an approval that also asks for a rewrite, each return a named error. The approval case does not call the model a second time.

### Copywriter

- The reply is exactly three captions, and the brief's banned word is in the prompt.
- Round 1 does not say "Change only that." A redo includes the Critic's feedback and that instruction.

### Strategist

- A successful search returns insights that each have text and a URL, and the tone comes from the brief. A result with no URL is dropped.
- An HTTP 500 returns `SEARCH_UNAVAILABLE` with empty lists. The search key is not in the reply.

### Designer

- The prompt names the product, setting, and mood, and it bans real faces, other brands' logos, and text in the picture.
- The reply is `{url, prompt}`. The image bytes are not returned. The Blob name is `campaigns/<run_id>/<round>-<n>.png`.
- A failed image call is tried once more with a safer description. A second failure returns an empty list and an error.

### Director

- One caption revision, then approval, ends `APPROVED` and calls the Project Manager.
- Five caption rejections keep the highest-scoring captions, never call the Designer, and end `MAX_REVISIONS_REACHED`. The Project Manager does not run.
- Critic comments are kept per agent. A copy revision and a later caption approval stay on the Copywriter list. An image approval stays on the Designer list. A `both` revision is stored on both lists.
- A Critic approval of the finished run stops at `review`. The next `/next` does not call the Project Manager. `POST /api/runs/{id}/approve` is what sends the run to the Project Manager.
- A caption that contains a banned word from the brief stays on `review`. Approve returns 409, the Critic verdict stays `APPROVED`, and the Project Manager is not called. `cheap` does not match `cheapest`.
- An image redo runs the Designer again and leaves the captions unchanged.
- A Designer failure ends `IMAGES_MISSING` and stays on `review`. The Project Manager is not called.
- A Notion error keeps the timeline and ends `NOTION_SYNC_FAILED`.
- `SEARCH_UNAVAILABLE` still reaches the Copywriter.
- An unparsed Critic reply does not spend a round. A bad verdict is sent back once, then the run ends `CRITIC_FORMAT_ERROR`.
- A timeout retries, then ends `AGENT_TIMEOUT`. An `httpx.ReadTimeout` takes the same 2 second and 5 second retries.

### Saved runs

Each of these outcomes is written to the run file: `AGENT_TIMEOUT`, `AGENT_ERROR`, `BAD_REPLY`, `CRITIC_FORMAT_ERROR`, `IMAGES_MISSING`, `NOTION_SYNC_FAILED`, and `MAX_REVISIONS_REACHED`.

Create, one `/next` step, and cancel work against a fake client. A cancel that arrives during a step is kept, the outcome stays empty, and the next `/next` does not call another agent. The progress page reads those steps. The command line prints an outcome. `vercel.json` allows 300 seconds on `app/main.py`.

### Project Manager and Notion

- Timeline dates stay on or before the launch date, earliest first.
- A Notion failure still returns the timeline.
- A second call for the same run id reuses the page whose body contains that id.
- A Notion 401 returns an error and does not create a page.

## Live campaigns

Harbor Coffee, Northwind Tea, and Rivermark Cola were run on December 15, 2026. Those runs used the real models, search, image API, Blob, and Notion. The failures and the fixes are in `docs/issues.md`.

One result from those runs is still open: if the Critic rejects the captions on all five rounds, the Designer does not run.

A campaign with no measured usage stores 0. Past runs shows a dash for that total. A measured total is also one row in `campaign_cost`.

## Not measured

The suite does not score caption quality, image fit, or dollar cost. These BRD targets are still goals:

- A run approved on round 2 finishes in under 3 minutes.
- A banned word never reaches the final page.
- Approved runs average an `image_match` score of 4 or higher.
- At least 70% of runs are approved on round 1 or 2.
- One full run costs under $0.50.

The form offers one image. Create stores `image_count` as 1 even when a request asks for more. The Designer reads `IMAGE_COUNT` from the environment, and that setting stays 1.

Send-back from review returns the same run to the copy or image lane with the person's note, and it does not call an agent in that request. Round 6 is refused. When `DATABASE_URL` is set, create, cancel, and list use the `runs` table and write no file. Each save also writes the estimate to `campaign_cost`. The suite hides that setting and keeps using a folder. A host with neither a database nor a surviving disk still writes under `/tmp`. Preview calls use the public production domain when `VERCEL_PROJECT_PRODUCTION_URL` is set.

## Related documents

- `docs/issues.md`
- `docs/PRD/Creative Studio product requirements (PRD).md`
- `docs/BRD/Creative Studio business requirements (BRD).md`
- `docs/Architecture/Creative Studio high-level design (HLD).md`
- `README.md`
