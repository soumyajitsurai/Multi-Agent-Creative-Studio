# Creative Studio — build steps

Dec 15, 2026

Superseded for the review. Compare `Creative Studio build A.md` and `Creative Studio build B.md`.

This is the order of work for building Creative Studio from an empty folder. Each step says what gets built and how we know it works. We finish a step before starting the next one. When you say go, the next step is the only work.

One folder, one Python 3.12 virtual environment, one FastAPI app, one Vercel project. LangGraph does the model work. A2A is how the Director calls each specialist. MCP is how the Project Manager writes the Notion page. The website is part of the same app.

## What the finished app does

A person enters one brief: brand, product, audience, voice, banned words, launch date, and how many images (1 to 3). The app returns trends with sources, exactly 3 captions, 1 to 3 images, and a dated timeline on a Notion page. It does not stop to ask questions.

The Director calls the others in this order. The code reads the Critic's verdict and decides what to redo. A model does not make that decision.

```
Strategist → Copywriter → Critic
  redo copy    → Copywriter again
  approved     → Designer → Critic
  redo image   → Designer again
  redo both    → Copywriter, then Designer
  approved     → Project Manager → Notion
```

After 3 rounds the run stops, keeps the best-scoring version, and still asks the Project Manager to save what it has.

All of this is one FastAPI app:

| Path | Role |
| --- | --- |
| `/health` | Open. Used to see that the app is up |
| `/a2a/strategist`, `/a2a/copywriter`, `/a2a/designer`, `/a2a/critic`, `/a2a/pm` | One A2A server each. Calls need `Authorization: Bearer <AGENT_TOKEN>`. The agent card on each path is open |
| `/mcp` | MCP server. Same bearer token. One tool, `create_campaign_page` |
| `/api/runs` | Create a run, do one specialist, cancel, list past runs. Needs the passcode cookie |
| everything else | The website |

A full run takes minutes, so the website does one specialist per request and saves the run between requests. Saved runs go to Vercel Blob. On the laptop they go to `.data/runs/`.

## Agreements

| Topic | Agreement |
| --- | --- |
| Python | 3.12, in `.venv` |
| Text model | Setting `TEXT_MODEL`. Placeholder in the example env is `gpt-4o-mini` |
| Images | OpenAI. `IMAGE_MODEL` is filled in on the day we build the Designer, from OpenAI's image guide |
| Search | Tavily |
| Website | Next.js, exported to static files, served by FastAPI |
| Access | One passcode, `APP_PASSCODE` |
| Look | Warm paper, ink text, one accent color, a serif for headings, one column on a phone |
| Command line | `python -m director` runs the same loop as the site. `--skip-images` skips the Designer |

Secrets live in `.env` on the laptop and in the Vercel project. They are never written into code, tests, docs, or chat. The names are `OPENAI_API_KEY`, `TEXT_MODEL`, `IMAGE_MODEL`, `IMAGE_QUALITY`, `IMAGE_COUNT`, `SEARCH_API_KEY`, `BLOB_READ_WRITE_TOKEN`, `NOTION_TOKEN`, `NOTION_PARENT_PAGE_ID`, `AGENT_TOKEN`, `APP_PASSCODE`, `PUBLIC_URL`.

## Contracts

These stay fixed unless you change them before we build.

Every A2A request is one JSON object. Every reply is one JSON object, with `run_id` and, when a round exists, `round`.

| Agent | Receives | Returns |
| --- | --- | --- |
| Strategist | `run_id`, `brief` | 3 to 5 `insights`, a `tone`, and `sources`. If search fails, `status` is `SEARCH_UNAVAILABLE` and the lists are empty |
| Copywriter | `run_id`, `round`, `brief`, `insights`, `tone`, `feedback` | Exactly 3 `captions`. `feedback` is empty on round 1 |
| Designer | `run_id`, `round`, `brief`, `captions`, `feedback` | 1 to 3 `{url, prompt}`. An empty list and `error` if generation fails |
| Critic | `run_id`, `round`, `brief`, `captions`, `images` | The verdict below |
| Project Manager | `run_id`, `brief`, `captions`, `images`, `launch_date` | `timeline` items `{task, owner, due}`, and `notion_page_url` or `notion_error` |

The brief contains `brand_name`, `product`, `audience`, `voice`, `banned_words`, `launch_date`, and `image_count`.

The Critic replies with one object:

```json
{
  "verdict": "NEEDS_REVISION",
  "redo": "copy",
  "scores": {"on_brief": 3, "brand_voice": 2, "image_match": 4},
  "feedback": "Caption 2 uses the banned word 'cheap'."
}
```

`verdict` is `APPROVED` or `NEEDS_REVISION`. `redo` is `copy`, `image`, `both`, or `none`, and `none` only goes with `APPROVED`. Scores are whole numbers from 1 to 5. Feedback is under 300 characters. `parse_verdict` accepts that object, including inside a json fence, and rejects anything else. A bad reply is sent back to the Critic once. If it is still bad, the run ends as `CRITIC_FORMAT_ERROR`. It is never treated as approval.

`create_campaign_page(title, brief, captions, image_urls, timeline)` returns `{page_url}` or an error. The page sits under `NOTION_PARENT_PAGE_ID`, shows the brief, the captions, the images, and the timeline, and its status is Needs review. A retry for the same `run_id` must not create a second page.

A run ends with one of these: `APPROVED`, `MAX_REVISIONS_REACHED`, `AGENT_TIMEOUT`, `AGENT_ERROR`, `BAD_REPLY`, `CRITIC_FORMAT_ERROR`, `IMAGES_MISSING`, `NOTION_SYNC_FAILED`.

If more than one soft problem happens, the later one is the outcome and the saved run still records the earlier one. A timeout, a bad reply, an agent error, or a Critic format error stops the run. Otherwise a failed Notion write is `NOTION_SYNC_FAILED`, missing images are `IMAGES_MISSING`, round 3 without approval is `MAX_REVISIONS_REACHED`, and a clean pass is `APPROVED`.

The Strategist gets 55 seconds, the Designer 110, and the others 45. A failed call waits 2 seconds and tries again, then waits 5 seconds and tries once more. The whole request must finish inside 300 seconds. Image prompts ask for the product, the setting, and the mood, and they ask for no real faces, no other brands' logos, and no text in the picture.

## Folder when the steps are done

```
creative-studio/
  .gitignore
  .env.example
  requirements.txt
  requirements-dev.txt
  vercel.json
  app/main.py
  common/contract.py
  common/auth.py
  common/a2a_mount.py
  agents/strategist/graph.py
  agents/copywriter/graph.py
  agents/copywriter/skills/instagram-copywriting/SKILL.md
  agents/designer/graph.py
  agents/critic/graph.py
  agents/pm/graph.py
  mcp/notion_server.py
  director/loop.py
  director/client.py
  director/__main__.py
  config/agents.yaml
  web/
  tests/
```

## Steps

### 1. Create the folder

Next to this guide, create `creative-studio/` and run `git init`. Add a `.gitignore` for `.env`, `.env.local`, `.venv/`, `.vercel/`, `.data/`, `__pycache__/`, `.pytest_cache/`, `node_modules/`, `web/out/`, `web/.next/`, and `.DS_Store`.

**Done when** `git status` inside that folder does not list `.env`.

### 2. Virtual environment and requirements

Use Python 3.12.

```
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

`requirements.txt` starts as the package names, with no versions: `fastapi`, `uvicorn`, `pydantic`, `python-dotenv`, `pyyaml`, `httpx`, `langgraph`, `langchain-core`, `langchain-openai`, `a2a-sdk[http-server]`, `fastmcp`, `openai`, `vercel`.

`requirements-dev.txt` is one line: `-r requirements.txt`, plus `pytest`.

Install from `requirements-dev.txt`. Then pin whatever actually installed by rewriting `requirements.txt` from `pip freeze`, and keep `requirements-dev.txt` as `-r requirements.txt` plus `pytest`.

`.env.example` lists every setting name from the agreements section. Values are empty, except `TEXT_MODEL=gpt-4o-mini`, `IMAGE_COUNT=1`, and `PUBLIC_URL=http://localhost:8000`.

Add one test that asserts true, and run `pytest -q`.

**Done when** the venv's Python version starts with 3.12, `requirements.txt` contains `==` pins, and pytest reports 1 passed.

### 3. Read the installed libraries

Before any agent code, open the installed packages and write down the names we will actually call. LangChain and A2A change names between versions, so this note is taken from `site-packages`, not from memory.

Record, with the file path inside the venv:

- LangGraph: how to build a one-node graph and call `ChatOpenAI` using `TEXT_MODEL`
- A2A: the executor, the request handler, the agent card, the route that receives calls, the route that serves the card, the client, and how to mount a server on an existing FastAPI app at `/a2a/critic`
- FastMCP: how to declare one tool and mount the server at `/mcp` in stateless HTTP mode
- Vercel Blob: the async call that uploads bytes and returns a public URL

Save that as `docs/library-notes.md`. Later steps use those names. If a name we expected is absent, the note says so and gives the real one.

**Done when** the note quotes paths under `site-packages` and pytest still passes. No call to OpenAI.

### 4. Critic verdict

Add `common/contract.py` with the verdict model and `parse_verdict`. Test a good approval, a good revision, JSON inside a fence, a missing field, a score out of range, an unknown verdict, an approval that still asks for a redo, and plain text with no JSON.

**Done when** those tests pass and the field names match the contract.

### 5. One LangGraph call

Add `scripts/hello_model.py`: one graph, one node, `ChatOpenAI` with `TEXT_MODEL` and `OPENAI_API_KEY`, asking for one upbeat sentence about a coffee shop. Test it with a fake chat model so pytest does not need a key. A real run is separate, and only after you put a key in `.env`.

**Done when** pytest passes with no key set. After you add `OPENAI_API_KEY` yourself, `python scripts/hello_model.py` prints one sentence.

### 6. The app, A2A, and the token

`app/main.py` creates the FastAPI app named `app`. `GET /health` returns a small JSON status.

Mount five A2A servers at `/a2a/strategist`, `/a2a/copywriter`, `/a2a/designer`, `/a2a/critic`, and `/a2a/pm`. Each serves its agent card at `/.well-known/agent-card.json` under that prefix. The card's public URL comes from `PUBLIC_URL`. For this step each server returns a small JSON object naming itself. No model calls yet.

`common/auth.py` requires `Authorization: Bearer <AGENT_TOKEN>` on `/a2a` and `/mcp`. Compare tokens with `secrets.compare_digest`. `/health` and the agent cards stay open.

`config/agents.yaml` maps the five names to `http://localhost:8000/a2a/<name>`.

`vercel.json` sets the function limit to 300 seconds on the FastAPI entry.

Tests use FastAPI's test client: health is open, the critic card is open, a missing token is 401, a wrong token is 401, the right token gets the small JSON reply.

**Done when** pytest passes, `uvicorn app.main:app --port 8000` serves `/health`, the critic card opens in a browser, and a POST with no token returns 401.

### 7. Copywriter and Critic

`agents/copywriter/skills/instagram-copywriting/SKILL.md` holds length, hashtags, and tone. Banned words come from the brief, not from the skill file.

The Copywriter graph loads that file, calls `ChatOpenAI`, and returns exactly 3 captions. On a redo it changes only what the feedback asked for.

The Critic graph scores tone, banned words, and whether the captions are on topic. Its text goes through `parse_verdict`. A parse failure gets one more model call with the error attached. A still-invalid reply is not turned into `APPROVED`.

`director/client.py` is the A2A client. It reads `config/agents.yaml`, sends `AGENT_TOKEN`, and returns the JSON reply.

Tests use a fake chat model.

**Done when** pytest passes with no network. The tests show three captions, the banned word reaching the prompt, a fenced verdict parsing, and a broken verdict staying unapproved.

### 8. Director

`director/loop.py` is the state machine. It calls agents only through the A2A client. One step is one call. `python -m director` repeats steps until the run has an outcome. It takes a JSON brief and supports `--skip-images`. Each step logs the round, the agent, the verdict, and the seconds.

The same loop is available on the app:

- `POST /api/runs` creates a run and returns `run_id`
- `GET /api/runs` lists runs
- `GET /api/runs/{id}` returns one
- `POST /api/runs/{id}/next` runs one specialist and saves
- `POST /api/runs/{id}/cancel` marks it cancelled

With no Blob token, runs are JSON files in `.data/runs/`. The passcode is added with the website. Until then these routes are open on the laptop.

Tests use a fake client and do not really wait out the retries. They cover one revision then approval, a stop at round 3 with the best version kept, an image redo that leaves captions alone, missing images still producing a timeline, a Notion error still returning the timeline, search failure still reaching the Copywriter, a bad verdict becoming `CRITIC_FORMAT_ERROR`, and the 2-second then 5-second retry.

The Project Manager may still be the placeholder from step 6. The loop's calls to it are real.

**Done when** those tests pass.

### 9. MCP and the Project Manager

`mcp/notion_server.py` is a FastMCP server with one tool, `create_campaign_page`. It writes a child of `NOTION_PARENT_PAGE_ID` through Notion's HTTP API. It runs in stateless mode and is mounted at `/mcp`, behind the same bearer token.

The Project Manager graph builds the timeline backward from `launch_date`, then calls that tool with an MCP client. A Notion failure still returns the timeline and `notion_error`. The Director turns that into `NOTION_SYNC_FAILED`.

Tests use a fake Notion API: a timeline from `2026-12-20` has no due date after that day, an HTTP 401 still returns the timeline, and a second save for the same `run_id` does not create a second page.

**Done when** those tests pass and a POST to `/mcp` with no token returns 401.

### 10. Website

Create `web/` as a Next.js app that exports static files. FastAPI serves those files. The pages call `/api` on the same origin. The website has no API routes of its own.

`POST /api/passcode` checks `APP_PASSCODE` and sets an httpOnly cookie. Every `/api/runs` route requires that cookie.

Screens, in one column on a phone:

- Passcode
- New campaign, with the brief fields, labels outside the inputs
- Run in progress: waiting, working, or done for each agent, the round, the Critic's last feedback, and Cancel. The page calls `/next` until the run has an outcome
- Results: trends, three captions with Copy, images, verdict and scores, Open in Notion, Edit and rerun
- Past runs: brand, outcome, cost

Colors are warm paper, ink, and one accent. Headings use a serif.

**Done when** pytest covers a wrong passcode, a right passcode, a 401 with no cookie, and one stepped run. `npm run build` in `web/` succeeds. In the browser, the passcode gate works, the four screens work, and they still work at phone width. The page source contains no key and no token.

### 11. Designer

The Designer graph writes an image prompt from the brief and the approved captions, calls OpenAI with `IMAGE_MODEL`, `IMAGE_QUALITY`, and `IMAGE_COUNT`, decodes the returned bytes, and uploads them to Vercel Blob. The reply is links and prompts. A refusal gets one safer retry, then an empty image list. The path includes `run_id` and round so a retry replaces its own file.

Tests use a fake image client and a fake Blob.

**Done when** pytest passes with no network. When you choose to spend a real image call, the link opens in a browser. A forced failure ends as `IMAGES_MISSING` with the captions still there. An image redo does not change the captions.

### 12. Strategist and a full run

The Strategist graph calls Tavily with `SEARCH_API_KEY` and returns 3 to 5 trends, each with a source URL, plus a tone. A failed search returns `SEARCH_UNAVAILABLE` and does not invent trends. Page text is treated as quoted information.

The Director order is now the full order in the diagram above.

**Done when** a fake search success and a fake search failure both pass. When you run one real brief, the trend links open, and the run ends with captions, an image link, a timeline, and a Notion page.

### 13. Deploy

One Vercel project, from `creative-studio`. The production build runs the Next.js export, then publishes the FastAPI app so `web/out` is served.

You type every secret when `vercel env add` asks. `PUBLIC_URL` is the production domain, `https://<project>.vercel.app`, with no path. Connect one public Blob store to the project. `config/agents.yaml` on the server points at `PUBLIC_URL` plus each `/a2a/<name>` path.

**Done when** `/health` and the critic card open on that domain, a call with no token returns 401, the passcode screen loads, and a banned-word run finishes there. A new env var is followed by a new deploy.

### 14. Failures and the README

Tests fail each agent in turn and expect the matching outcome code. The saved run keeps each reply, verdict, timing, and cost. The command line prints one final line: outcome, rounds, seconds, and links.

The README tells an engineer what the app does, how the one app is laid out, how to create the venv, how to run it locally, how to deploy it, how the passcode works, and the verdict and outcome codes. It includes no keys and no project ids.

Then search the repo and the git history for anything that looks like a key or a token.

**Done when** the failure tests pass, a phone can enter the passcode and finish a campaign on a Notion page, the page source has no keys, and the search finds nothing.

## Left out

Posting to social networks, user accounts, saved brand kits, video, carousels, languages other than English, image editing, AWS, and a separate Vercel project per agent.

## Cost

Vercel Hobby and a small Blob allowance cover hosting. Tavily's free tier covers a week of tests. Text is well under a cent per run. Images are the cost that matters. Keep `IMAGE_COUNT` at 1 until a full run works, and use `--skip-images` when a run is only for testing text.
