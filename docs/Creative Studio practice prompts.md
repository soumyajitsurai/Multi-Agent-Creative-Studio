# Creative Studio — practice prompts

Follow these prompts, one at a time. Paste one prompt. Run its check yourself. Then stop. Do not paste the next prompt until that check passes.

These prompts do not deploy, commit, or call a paid API. You type any secret into `.env` yourself.

Each prompt includes the contract and the library calls it needs. Work only inside `creative-studio/`.

Run tests from the project folder, the folder that contains `common/` and `tests/`, with `python -m pytest -q`.

Each step has three sections: purpose, Prompt, and Expected outcome.

## 1. Folder

### purpose

Give the app its own folder and keep secrets and build output out of git.

### Prompt

```
Create a folder named creative-studio next to this guide.
Run git init inside it.
Add a .gitignore for .env, .env.local, .venv/, .vercel/, .data/,
__pycache__/, .pytest_cache/, node_modules/, web/out/, web/.next/,
and .DS_Store.
Do nothing else.
```

### Expected outcome

`git status` does not list `.env`.


## 2. Virtual environment

### purpose

Give the app a Python 3.12 environment before any packages are installed.

### Prompt

```
Inside creative-studio, create a Python 3.12 virtual environment
named .venv. Do not install packages. Do not add other files.
```

### Expected outcome

`source .venv/bin/activate`, then `python -c "import sys; print(sys.version)"` starts with `3.12`.


## 3. Install the packages

### purpose

Install the app libraries and pin those packages.

### Prompt

```
With .venv active, install these packages and nothing else:
fastapi uvicorn pydantic python-dotenv pyyaml httpx langgraph
langchain-core langchain-openai "a2a-sdk[http-server]" fastmcp
openai vercel
Write requirements.txt with only these packages, each pinned with ==.
Do not list their dependencies.
Write requirements-dev.txt as "-r requirements.txt" plus pytest.
Install pytest.
Do not write application code.
```

### Expected outcome

`requirements.txt` contains `==`. `python -c "import fastapi, langgraph, fastmcp"` prints nothing.


## 4. Example env file

### purpose

List every setting name so secrets are typed later, not written into the repo.

### Prompt

```
Add .env.example with these names and no secrets.
TEXT_MODEL=gpt-4o-mini
IMAGE_COUNT=1
PUBLIC_URL=http://localhost:8000
Leave every other value empty:
OPENAI_API_KEY, IMAGE_MODEL, IMAGE_QUALITY, SEARCH_API_KEY,
BLOB_READ_WRITE_TOKEN, NOTION_TOKEN, NOTION_PARENT_PAGE_ID,
AGENT_TOKEN, APP_PASSCODE.
Do nothing else.
```

### Expected outcome

the file has names only. `.env` does not exist yet.


## 5. One passing test

### purpose

Prove pytest runs before any application code.

### Prompt

```
Add tests/test_smoke.py with one test that asserts True.
From the project folder, run python -m pytest -q and show the output. Do nothing else.
```

### Expected outcome

pytest says `1 passed`.


## 6. Verdict model

### purpose

Fix the Critic's reply shape before any parsing or agent code.

### Prompt

```
In common/contract.py add a Pydantic model for the verdict only.
verdict is APPROVED or NEEDS_REVISION.
redo is copy, image, both, or none. none is allowed only with APPROVED.
scores has on_brief, brand_voice, and image_match.
Each score is a whole number from 1 to 5.
feedback is a string under 300 characters.
Do not add parse_verdict. Do not add tests.
```

### Expected outcome

the fields are `verdict`, `redo`, `scores.on_brief`, `scores.brand_voice`, `scores.image_match`, `feedback`.


## 7. Parse the verdict

### purpose

Turn the Critic's text into that model, and reject a reply that breaks it.

### Prompt

```
In common/contract.py add parse_verdict(text).
It finds one JSON object, including inside a json fence, validates
it with the model, and raises CriticFormatError when the verdict,
redo, scores, or feedback break the contract.
Do not add tests yet.
```

### Expected outcome

`parse_verdict` exists and an approval whose redo is `copy` raises `CriticFormatError`.


## 8. Verdict tests

### purpose

Lock the parser against the cases that must pass and the cases that must fail.

### Prompt

```
Add tests for parse_verdict only:
good APPROVED, good NEEDS_REVISION, JSON inside a fence,
a missing field, a score out of range, an unknown verdict,
APPROVED that still asks for a redo, and plain text.
From the project folder, run python -m pytest -q. Do not call a model.
```

### Expected outcome

at least 8 tests passed.


## 9. One LangGraph graph

### purpose

Prove one LangGraph node can call ChatOpenAI with TEXT_MODEL before any agent is built.

### Prompt

```
Add scripts/hello_model.py.
Build one graph with one node. The node reads TEXT_MODEL from the environment, calls ChatOpenAI, and returns the reply text.
Send exactly this text: Write one upbeat sentence about a coffee shop.
Use StateGraph. Add the node, connect START to that node, connect that node to END, and compile the graph.
OPENAI_API_KEY stays in the environment. Do not write the key in code.
Add a test that uses a fake chat model.
Do not call OpenAI.
```

### Expected outcome

from the project folder, `python -m pytest -q` passes with no API key set.


## 10. Health route

### purpose

Start the FastAPI app with one open route.

### Prompt

```
Add app/main.py with a FastAPI app named app.
GET /health returns {"status": "ok"}.
Do not add A2A yet.
Add a test for /health. From the project folder, run python -m pytest -q.
```

### Expected outcome

the new test passes. You can also run `uvicorn app.main:app --port 8000` and open `/health`.


## 11. Bearer token

### purpose

Require the agent token on /a2a and /mcp before any agent is mounted.

### Prompt

```
Add common/auth.py.
Requests under /a2a and /mcp need
Authorization: Bearer <AGENT_TOKEN>.
Compare the token with secrets.compare_digest.
GET /health stays open.
Missing AGENT_TOKEN at startup names that setting.
Do not print the token. Do not mount agents yet.
```

### Expected outcome

a test client gets 200 from `/health` with no token.


## 12. Critic A2A mount

### purpose

Mount the first specialist so its card is public and a call needs the token.

### Prompt

```
Mount one smoke agent at /a2a/critic.
Build an AgentCard named Critic. Its interface is JSONRPC at http://localhost:8000/a2a/critic, protocol version 1.0.
Use AgentExecutor, DefaultRequestHandler, and InMemoryTaskStore.
Add create_agent_card_routes and create_jsonrpc_routes on a small app, then mount that app at /a2a/critic.
The card is at /a2a/critic/.well-known/agent-card.json and is open.
A POST with no token returns 401.
A POST with the right token returns {"agent": "critic", "ok": true}.
No model call. Add tests. From the project folder, run python -m pytest -q.
```

### Expected outcome

pytest passes. In the browser the critic card opens. `curl -X POST http://localhost:8000/a2a/critic/` with no token returns 401.


## 13. The other four mounts

### purpose

Mount the remaining specialists the same way and record their local addresses.

### Prompt

```
Mount smoke agents at /a2a/strategist, /a2a/copywriter,
/a2a/designer, and /a2a/pm.
Use the same AgentCard, DefaultRequestHandler, InMemoryTaskStore,
create_agent_card_routes, create_jsonrpc_routes, and app.mount
calls as the critic, with each agent's own name and path.
Each reply names its own agent.
Add config/agents.yaml pointing all five at
http://localhost:8000/a2a/<name>.
Add vercel.json with maxDuration 300 on the FastAPI entry.
From the project folder, run python -m pytest -q.
```

### Expected outcome

all five cards open without a token. A POST without a token is 401.


## 14. Copywriter skill file

### purpose

Put caption length, hashtags, and tone in a file the graph can load.

### Prompt

```
Create agents/copywriter/skills/instagram-copywriting/SKILL.md.
Write rules for caption length, hashtags, and tone.
Do not put banned words in this file. Do not write the graph yet.
```

### Expected outcome

the file exists and does not list banned words.


## 15. Copywriter graph

### purpose

Replace the copywriter smoke agent with a graph that returns exactly three captions.

### Prompt

```
Add agents/copywriter/graph.py, a LangGraph graph that loads the
skill file, calls ChatOpenAI with TEXT_MODEL, and returns exactly
3 captions.
It receives run_id, round, brief, insights, tone, and feedback.
feedback is empty on round 1. On a redo, include that feedback and
tell the graph to change only that.
Replace the copywriter smoke agent with this graph.
Test it with a fake model. From the project folder, run python -m pytest -q. Do not call OpenAI.
```

### Expected outcome

the fake-model test sees three captions, and the banned word from the brief is in the prompt.


## 16. Critic graph

### purpose

Replace the critic smoke agent with a graph that returns a parsed verdict.

### Prompt

```
Add agents/critic/graph.py. It scores tone, banned words, and
whether the captions are on topic, and returns the verdict JSON.
Run the text through parse_verdict. On a parse error, call the
model once more with that error. Never turn a bad reply into
APPROVED.
Replace the critic smoke agent with this graph.
Test with a fake model. From the project folder, run python -m pytest -q.
```

### Expected outcome

a fenced verdict passes, and a verdict missing a field is not `APPROVED`.


## 17. A2A client

### purpose

Give the Director one way to call a specialist and read its JSON reply.

### Prompt

```
Add director/client.py. It reads config/agents.yaml, sends AGENT_TOKEN, posts one JSON object, and returns the JSON reply.
Resolve the card with A2ACardResolver, then create_client with ClientConfig streaming set to false.
Build the message with new_text_message and Role.ROLE_USER, and send it as a SendMessageRequest.
Send AGENT_TOKEN on the httpx client as Authorization: Bearer <AGENT_TOKEN>.
The message body is one JSON object. The reply is one JSON object.
Test it against the FastAPI test client, not the network.
From the project folder, run python -m pytest -q.
```

### Expected outcome

the test gets the critic JSON back only when the token is sent.


## 18. Director step

### purpose

Make one specialist call and save the new state, before any loop.

### Prompt

```
Add director/loop.py with one function that performs exactly one
agent call through director/client.py and returns the new state.
Do not loop yet. Test one call with a fake client. From the project folder, run python -m pytest -q.
```

### Expected outcome

one test shows a single call and an updated state.


## 19. Revision loop

### purpose

Repeat specialist calls until the Critic approves or three rounds are used.

### Prompt

```
Extend director/loop.py so it repeats steps until the Critic
approves or 3 rounds are done.
On NEEDS_REVISION it reruns only what redo names.
At round 3 it keeps the best-scoring version and sets
MAX_REVISIONS_REACHED.
Test two cases with a fake client: revise once then approve,
and never approve.
From the project folder, run python -m pytest -q. Do not sleep.
```

### Expected outcome

both tests pass.


## 20. The other outcomes

### purpose

Cover the remaining ways a run can finish without a real network call.

### Prompt

```
Add the remaining outcomes to the loop, still with a fake client:
image redo leaves captions unchanged,
designer failure becomes IMAGES_MISSING and still asks pm for a timeline,
notion_error becomes NOTION_SYNC_FAILED and keeps the timeline,
SEARCH_UNAVAILABLE still reaches the copywriter,
a bad verdict is retried once then becomes CRITIC_FORMAT_ERROR.
Timeouts retry after 2 seconds and 5 seconds without really waiting.
From the project folder, run python -m pytest -q.
```

### Expected outcome

one test passes for each of those cases.


## 21. Command line

### purpose

Run the same loop from the terminal and print each step.

### Prompt

```
Add director/__main__.py so `python -m director` reads a JSON brief
and runs the loop until it has an outcome.
Support --skip-images.
Print one line per step: round, agent, verdict, seconds.
Print one final line: outcome, rounds, seconds.
Do not call a real agent. Show me the command.
```

### Expected outcome

`python -m director --help` runs. A test with a fake client prints an outcome code.


## 22. Run routes

### purpose

Let the website advance one specialist at a time and save the run on disk.

### Prompt

```
On the same FastAPI app add:
POST /api/runs
GET /api/runs
GET /api/runs/{id}
POST /api/runs/{id}/next
POST /api/runs/{id}/cancel
/next performs one specialist call.
Save runs as JSON in .data/runs/{id}.json.
Leave these routes open for now.
Test create, next, and cancel with a fake client. From the project folder, run python -m pytest -q.
```

### Expected outcome

those tests pass, and `.data/` is gitignored.


## 23. Notion tool

### purpose

Create one campaign page, and refuse a second page for the same run.

### Prompt

```
Add create_campaign_page with this shape. Do not mount it yet.

    from fastmcp import FastMCP

    mcp = FastMCP("notion")

    @mcp.tool
    def create_campaign_page(
        title: str,
        brief: str,
        captions: list[str],
        image_urls: list[str],
        timeline: list[dict],
        run_id: str,
    ) -> dict:
        return {"page_url": page_url}

It creates a child page under NOTION_PARENT_PAGE_ID with status
Needs review, and returns {page_url} or {error}.
A second call with the same run_id must not create another page.
Test it with a fake Notion HTTP client. From the project folder, run python -m pytest -q.
```

### Expected outcome

a timeline is not required in this test. The duplicate-run test passes, and a fake HTTP 401 returns an error.


## 24. Mount MCP

### purpose

Serve that tool at /mcp behind the same bearer token.

### Prompt

```
Mount the FastMCP server at /mcp in stateless mode, with only
create_campaign_page.

    mcp_app = mcp.http_app(stateless_http=True)
    app.mount("/mcp", mcp_app)

The existing bearer check must cover /mcp.
Add a test that POST /mcp with no token returns 401.
From the project folder, run python -m pytest -q. Do not call Notion.
```

### Expected outcome

that 401 test passes, and `/health` still opens with no token.


## 25. Project Manager

### purpose

Build the timeline from the launch date and save it through the Notion tool.

### Prompt

```
Add agents/pm/graph.py.
It builds a timeline working backward from launch_date, then calls
the MCP tool with the bearer token.
On failure the reply still includes the timeline and notion_error.
Replace the pm smoke agent with this graph.
Test launch_date 2026-12-20 and a Notion failure. From the project folder, run python -m pytest -q.
```

### Expected outcome

no due date is after 2026-12-20, and the failure test still returns the timeline.


## 26. Passcode

### purpose

Close the run routes behind one passcode cookie.

### Prompt

```
Add POST /api/passcode. It compares the body to APP_PASSCODE with
a constant-time compare and sets an httpOnly cookie.
Every /api/runs route returns 401 without that cookie.
/health, agent cards, and /a2a cards stay open.
Test a wrong code, a right code, and a run call with no cookie.
From the project folder, run python -m pytest -q.
```

### Expected outcome

those three tests pass.


## 27. Website shell

### purpose

Start the static site with the passcode screen and an empty campaign form.

### Prompt

```
Create web/ as a Next.js app that exports static files.
FastAPI serves web/out.
Add only the passcode screen and the new-campaign form:
brand, product, audience, voice, banned words, launch date,
image count locked at 1. Labels sit outside the fields.
One column. Warm paper, ink, one accent, a serif for headings.
The form does not call the API yet.
Do not deploy.
```

### Expected outcome

`npm run build` inside `web/` succeeds. You open the site, a wrong passcode is refused, and the form fits a narrow window.


## 28. Progress page

### purpose

Show the run moving one specialist at a time.

### Prompt

```
Add the run-in-progress page.
After Start, create a run, then call /api/runs/{id}/next until
the run has an outcome or is cancelled.
Show one row per agent, the round, and the last Critic feedback.
Update the page without a full reload.
Do not call OpenAI from a test.
```

### Expected outcome

you start a run in the browser and the rows change. If you have no API key yet, use the fake client path and confirm the page still renders waiting, working, and done.


## 29. Results and past runs

### purpose

Show the finished campaign and the list of earlier runs.

### Prompt

```
Add the results page: trends, three captions with a Copy button,
images, verdict and scores, Open in Notion, and Edit and rerun.
Add past runs: brand, outcome, cost. A row opens that run.
Keep the same look and the one-column layout.
```

### Expected outcome

you can open a past run, see results, go back, and edit sends you to the form with the brief filled in.


## 30. Designer prompt

### purpose

Write the image prompt before any image call or upload.

### Prompt

```
Add the Designer graph's prompt step only.
Build one image prompt from the brief and the approved captions:
product, setting, mood, no real faces, no other brands' logos,
no text in the picture.
Do not call OpenAI. Do not upload.
Test the prompt text. From the project folder, run python -m pytest -q.
```

### Expected outcome

the test sees the product name and the bans on faces, logos, and text.


## 31. Designer image and Blob

### purpose

Generate the images, store them, and return links instead of bytes.

### Prompt

```
Finish the Designer graph: call OpenAI with IMAGE_MODEL,
IMAGE_QUALITY, and IMAGE_COUNT, decode the bytes, and upload with:

    from vercel import blob

    uploaded = await blob.put_blob(
        f"campaigns/{run_id}/{round}-1.png",
        image_bytes,
        access="public",
        content_type="image/png",
        allow_overwrite=True,
    )
    url = uploaded.url

Return {url, prompt}. Do not return the bytes.
One safer retry, then an empty list and error.
Wire it to /a2a/designer.
Tests use a fake image client and a fake Blob. From the project folder, run python -m pytest -q.
```

### Expected outcome

pytest passes with no network. `--skip-images` still skips this agent.


## 32. Strategist

### purpose

Fetch sourced trends, or stop with an empty result when search fails.

### Prompt

```
Add agents/strategist/graph.py.
Call Tavily with SEARCH_API_KEY and return 3 to 5 insights,
each with a source URL, plus a tone.
On failure return SEARCH_UNAVAILABLE and empty lists.
Do not invent a trend.
Wire it to /a2a/strategist.
Test a fake success and a fake HTTP 500. From the project folder, run python -m pytest -q.
```

### Expected outcome

both tests pass, and the Director order is Strategist, then the copy loop, then Designer, then Project Manager.


## 33. Failure tests

### purpose

Prove each forced failure ends on the matching outcome and is kept in the saved run.

### Prompt

```
Add one test per agent that forces a failure and expects this
outcome: AGENT_TIMEOUT, AGENT_ERROR, BAD_REPLY,
CRITIC_FORMAT_ERROR, IMAGES_MISSING, NOTION_SYNC_FAILED,
MAX_REVISIONS_REACHED.
The saved run keeps each reply, verdict, timing, and cost.
From the project folder, run python -m pytest -q. No real network.
```

### Expected outcome

those tests pass.


## 34. README

### purpose

Leave an engineer enough in one file to run the app locally.

### Prompt

```
Write README.md for an engineer: what the app does, the one-app
layout, how to create the venv, how to run it locally, how the
passcode works, the verdict, and the outcome codes.
No keys and no project ids.
Do not search the repo yet.
```

### Expected outcome

you can follow the local run section without opening another file.


## 35. Secret scan

### purpose

Find any key, token, or password before the app is shared.

### Prompt

```
Search the repo and the git history for strings that look like
keys, tokens, or passwords.
List every hit with file and line.
Do not change files.
```

### Expected outcome

the list is empty, or you remove any real secret before continuing.


Deploy stays with you. When prompt 35 is clean, ask for the deploy commands as their own step. Do not combine them with this prompt.
