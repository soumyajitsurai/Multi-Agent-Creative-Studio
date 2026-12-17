# Creative Studio (Vercel) code review and rubric scores

Dec 17, 2026 · @Soumyajit Surai

## The short version

The loop, the critic’s verdict contract, the human review step and the tests are strong. They are the best part of the build. On the official #6 rubric I score it **71 / 100**, and **80 / 100** on the general 7-part rubric that your own doc scores at 87.

Nearly all of the gap comes from one thing: **the A2A layer is mostly for show.** Each agent publishes a real Agent Card, but the Director then calls it with a plain JSON POST, not an A2A `message/send`. The real A2A route (`/rpc`) runs an executor that does nothing. A grader who opens `director/client.py` will see this in a minute.

Think of it like a restaurant. The kitchen has five chefs with name tags (the Agent Cards), but the waiter shouts orders through the door in plain English instead of using the ticket system the name tags advertise.

I ignored everything under `docs/SKIP/`. I read every code file in the dump (app, director, agents, common, notion, config, tests, web) plus README, the rubric doc, the testing doc and issues.md.

## Scores on the official #6 rubric (71 / 100)

| Area | Max | Score | Why |
| --- | --- | --- | --- |
| Orchestration | 20 | 16 | A clear state machine in `director/loop.py`: strategist, then copy and image lanes, critic, human review, PM. Round cap of 5, retries at 2s and 5s, keeps the best round, cancel works. Loses points because every agent runs in one FastAPI process and the web page drives each step. |
| Quality gate | 20 | 16 | A Pydantic `Verdict` with a rule that APPROVED must mean redo is none, one retry on a bad format, a whole-word banned-word check, a human Approve and Send back with notes. Loses points because the critic never sees the image (only its URL as text), and the CLI path auto-approves with no banned-word check. |
| A2A | 15 | 6 | Agent Cards are served at `/.well-known/agent-card.json`, and auth uses a bearer token. But `call_agent` posts plain JSON to `{url}/`. `SmokeExecutor.execute()` returns nothing, and the card URLs are hard-coded to `http://localhost:8000`, so they’re wrong in production. |
| Images | 15 | 10 | gpt-image, a safer prompt retry, upload to Vercel Blob, shown in the UI and in Notion. Loses points because the designer prompt puts the audience in as the setting and the voice in as the mood, the critic can’t judge the picture, and 5 rejected caption rounds end with no image (your open issue). |
| Skills and MCP | 10 | 8 | The copywriter loads a real `SKILL.md`. The Notion tool is a FastMCP server at `/mcp` with token auth, and it won’t make the same page twice. Loses a little because only one agent uses a skill, and the MCP server lives in the same app it serves. |
| Reliability | 10 | 8 | A clear set of outcome codes (AGENT\_TIMEOUT, BAD\_REPLY, CRITIC\_FORMAT\_ERROR, IMAGES\_MISSING, NOTION\_SYNC\_FAILED and more), retries, and runs saved to Postgres. Loses points because the model calls run synchronously inside async handlers, which blocks the server, and a few `except Exception` blocks throw the real error away. |
| Deploy | 10 | 7 | Live on Vercel, with Neon Postgres, Blob, a 300-second limit and a passcode. Loses points because the passcode cookie stores the raw passcode, with no expiry and no Secure flag, every user sees every run, and all five agents are one serverless function. |

## Scores on the general 7-part rubric (80 / 100)

| Area | Max | Your doc | Mine | Main reason for the difference |
| --- | --- | --- | --- | --- |
| Architecture and orchestration | 20 | — | 17 | A strong loop, but not distributed |
| Grounding and correctness | 20 | — | 14 | The “trends” are raw search-result titles, and the critic scores the image without seeing it |
| Tools, integrations and data safety | 20 | — | 15 | Raw passcode in the cookie, public image links |
| Human in the loop and quality gate | 10 | — | 9 | Approve, send back and cancel all work, and the server checks them |
| Robustness | 10 | — | 8 | Good error codes; sync calls and swallowed errors |
| Testing and eval | 10 | — | 9 | 93 tests with fakes and 3 live runs; no eval of caption quality |
| Code, docs and demo | 10 | — | 8 | Clear README and issue log; some dead code (private Blob path) |

I’ve left your doc’s per-area numbers out because I only have its total (87) to hand.

## Findings, most important first

### High

1. **A2A is a plain POST.** `director/client.py`: `call_agent` resolves the card and builds a client, then ignores it and does `http.post(f"{url}/", json=body)`. `app/smoke.py` mounts `Route("/", endpoint=post)` beside the JSON-RPC app at `/rpc`, whose `SmokeExecutor.execute()` returns `None`. Your own `tests/test_director_client.py` proves the plain-POST path. **Fix:** move each agent’s handler into an `AgentExecutor.execute()` that reads the message text and enqueues the reply, and have `call_agent` use the a2a client’s `send_message` against `/rpc`. Worth about 6 to 8 points.
2. **The critic is blind to the image.** `agents/critic/graph.py` passes image URLs as text. A score for `image_match` is a guess. **Fix:** send the image as an `image_url` content part to gpt-4o-mini, which can see pictures. Worth about 3 points across Quality gate and Images.
3. **The Agent Card URLs say localhost.** `test_agent_cards_are_open` even asserts `http://localhost:8000`. On Vercel any real A2A client would follow that link and fail. **Fix:** build the URL from `public_base()`.

### Medium

4. **Mixed-up fields in the designer prompt.** `agents/designer/graph.py` uses `setting=brief["audience"]` and `mood=brief["voice"]`. Pictures come out as “a scene of people who want a slower morning”. Pass the product, and describe the audience and voice in plain words.
5. **Synchronous model calls in async handlers.** The copywriter’s `chain.invoke` and the strategist’s sync `httpx` block the event loop. With one process serving everything, one slow call freezes every other request. Use `ainvoke` and `httpx.AsyncClient`.
6. **The passcode cookie.** `common/auth.py` stores the passcode itself in the cookie. Anyone who sees the cookie has the passcode forever. Use a signed session value with an expiry, and set `secure=True` and `httponly=True`.
7. **The CLI path skips the banned-word check** and approves on any clean verdict. The web path checks it. Make both paths use the same gate.
8. **The strategist’s “trends” are search titles.** `agents/strategist/graph.py` returns Tavily result titles as insights. Have the model turn the top results into 3 short insights, each with its source link.

### Low

9. Dead code: `_use_blob()` in `app/runs.py` always returns False, so the private-image path (and its test) never runs in production. Either turn it on or remove it.
10. `except Exception` in the designer and in `advance()` loses the error detail. Log it before turning it into AGENT\_ERROR.
11. Runs aren’t scoped to a person: one passcode, one shared list. That’s fine for a demo, but say so if asked about data.
12. `.env.example` names `IMAGE_MODEL=gpt-image-2.6-sunburst`. Check that this is the model you mean to show, since it’s the one people will copy.
13. `tests/test_smoke.py` asserts `True`. Delete it, so the test count stays honest.

## What’s genuinely strong (say this in the demo)

- **The verdict contract.** One Pydantic model, a rule that APPROVED means redo is none, a retry on a bad format, and a named error when it still fails.
- **The human gate is enforced on the server**, not just hidden in the page: `/approve` returns 409 on a banned word, on MAX\_REVISIONS\_REACHED or on IMAGES\_MISSING.
- **Keep-best across rounds**, so a round that gets worse never replaces a better one.
- **The outcome codes.** Every way a run can end has a name, which makes the “one real failure” slide easy.
- **The tests** cover the loop, the client, auth, the passcode, MCP, Notion and each agent with fakes, and run with no keys.

## What I’d fix before Sunday, in order

1. Real A2A calls (finding 1), plus card URLs from `public_base()` (finding 3). This is the biggest swing in points, and it’s about a half day of work.
2. Let the critic see the image (finding 2). About an hour.
3. Fix the designer prompt fields (finding 4). About 15 minutes.
4. If there’s time: async calls and the cookie (findings 5 and 6).

If you can’t fix A2A in time, say it plainly in the demo: “Agents publish A2A cards; the Director’s transport is plain JSON today, and moving to `message/send` is next.” An honest gap costs fewer points than one the grader finds.
