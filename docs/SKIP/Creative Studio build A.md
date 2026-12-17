# Creative Studio — build A

Agents first. The website comes after a command-line run can finish.

Version B is the other guide. It builds the screens first and fills in the agents after you can click through them. The finished app is the same in both.

One folder, one Python 3.12 virtual environment, one FastAPI app, one Vercel project. We finish a step before the next one starts.

## Finished app

A person enters one brief: brand, product, audience, voice, banned words, launch date, and an image count from 1 to 3. The app returns sourced trends, exactly 3 captions, 1 to 3 images, and a dated timeline on a Notion page. It does not stop to ask questions.

The Director calls the specialists. Code reads the Critic and decides what to redo.

```
Strategist → Copywriter → Critic
  redo copy    → Copywriter again
  approved     → Designer → Critic
  redo image   → Designer again
  redo both    → Copywriter, then Designer
  approved     → Project Manager → Notion
```

Three rounds is the maximum. The best-scoring version is kept. The Project Manager still saves what exists.

| Path | Role |
| --- | --- |
| `/health` | Open |
| `/a2a/strategist`, `/a2a/copywriter`, `/a2a/designer`, `/a2a/critic`, `/a2a/pm` | A2A. Calls need `Authorization: Bearer <AGENT_TOKEN>`. Each agent card is open |
| `/mcp` | MCP server, same token, one tool: `create_campaign_page` |
| `/api/runs` | Create a run, run one specialist, cancel, list. Needs the passcode cookie |
| everything else | The website |

One website request runs one specialist, then saves the run. Blob stores runs in production. The laptop uses `.data/runs/`.

## Agreements

Python 3.12. Text model setting `TEXT_MODEL`, example value `gpt-4o-mini`. Images from OpenAI, model id chosen from OpenAI's image guide on the Designer step. Search is Tavily. The website is Next.js, exported to static files and served by FastAPI. One passcode, `APP_PASSCODE`. Look: warm paper, ink text, one accent, a serif for headings, one column on a phone. `python -m director` runs the same loop, and `--skip-images` skips the Designer.

Setting names, values only in `.env` and in Vercel: `OPENAI_API_KEY`, `TEXT_MODEL`, `IMAGE_MODEL`, `IMAGE_QUALITY`, `IMAGE_COUNT`, `SEARCH_API_KEY`, `BLOB_READ_WRITE_TOKEN`, `NOTION_TOKEN`, `NOTION_PARENT_PAGE_ID`, `AGENT_TOKEN`, `APP_PASSCODE`, `PUBLIC_URL`.

## Contracts

Every A2A message is one JSON object. Replies include `run_id` and, when a round exists, `round`.

| Agent | Receives | Returns |
| --- | --- | --- |
| Strategist | `run_id`, `brief` | 3 to 5 `insights`, a `tone`, `sources`. On failure, `status` is `SEARCH_UNAVAILABLE` and the lists are empty |
| Copywriter | `run_id`, `round`, `brief`, `insights`, `tone`, `feedback` | Exactly 3 `captions`. `feedback` is empty on round 1 |
| Designer | `run_id`, `round`, `brief`, `captions`, `feedback` | 1 to 3 `{url, prompt}`, or an empty list and `error` |
| Critic | `run_id`, `round`, `brief`, `captions`, `images` | The verdict |
| Project Manager | `run_id`, `brief`, `captions`, `images`, `launch_date` | `timeline` of `{task, owner, due}`, plus `notion_page_url` or `notion_error` |

Brief fields: `brand_name`, `product`, `audience`, `voice`, `banned_words`, `launch_date`, `image_count`.

```json
{
  "verdict": "NEEDS_REVISION",
  "redo": "copy",
  "scores": {"on_brief": 3, "brand_voice": 2, "image_match": 4},
  "feedback": "Caption 2 uses the banned word 'cheap'."
}
```

`verdict` is `APPROVED` or `NEEDS_REVISION`. `redo` is `copy`, `image`, `both`, or `none`, and `none` only with `APPROVED`. Scores are whole numbers from 1 to 5. Feedback is under 300 characters. `parse_verdict` accepts the object, including inside a json fence, and rejects anything else. One retry, then `CRITIC_FORMAT_ERROR`. A bad verdict is never approval.

`create_campaign_page(title, brief, captions, image_urls, timeline)` returns `{page_url}` or an error. The page is a child of `NOTION_PARENT_PAGE_ID`, status Needs review. The same `run_id` must not create a second page.

Outcomes: `APPROVED`, `MAX_REVISIONS_REACHED`, `AGENT_TIMEOUT`, `AGENT_ERROR`, `BAD_REPLY`, `CRITIC_FORMAT_ERROR`, `IMAGES_MISSING`, `NOTION_SYNC_FAILED`.

A timeout, agent error, bad reply, or Critic format error stops the run. Otherwise the outcome is `NOTION_SYNC_FAILED` if Notion failed, `IMAGES_MISSING` if there are no images, `MAX_REVISIONS_REACHED` if round 3 failed to approve, or `APPROVED`. The saved run keeps the earlier problem too.

Timeouts: Strategist 55 seconds, Designer 110, others 45. Retry after 2 seconds, then after 5. The whole request stays under 300 seconds. Image prompts name the product, setting, and mood, and ask for no real faces, no other brands' logos, and no text in the picture. Search text is quoted information.

## Folder

```
creative-studio/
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

### 1. Folder

Create `creative-studio/` next to this guide. `git init`. Ignore `.env`, `.env.local`, `.venv/`, `.vercel/`, `.data/`, `__pycache__/`, `.pytest_cache/`, `node_modules/`, `web/out/`, `web/.next/`, and `.DS_Store`.

**Done when** `git status` does not list `.env`.

### 2. Virtual environment and requirements

```
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Install `fastapi`, `uvicorn`, `pydantic`, `python-dotenv`, `pyyaml`, `httpx`, `langgraph`, `langchain-core`, `langchain-openai`, `a2a-sdk[http-server]`, `fastmcp`, `openai`, `vercel`, and `pytest`. Pin the installed versions into `requirements.txt`. `requirements-dev.txt` is `-r requirements.txt` plus `pytest`.

`.env.example` lists the setting names. Values are empty except `TEXT_MODEL=gpt-4o-mini`, `IMAGE_COUNT=1`, and `PUBLIC_URL=http://localhost:8000`.

**Done when** Python in the venv is 3.12, `requirements.txt` has `==` pins, and one pytest passes.

Library calls for LangGraph, A2A, MCP, and Blob are already in `docs/library-notes.md`, next to these guides. Later steps copy those calls.

### 3. Verdict

`common/contract.py` holds the verdict model and `parse_verdict`. Tests cover a good approval, a good revision, a fenced JSON object, a missing field, a bad score, an unknown verdict, an approval that still asks for a redo, and plain text.

**Done when** those tests pass and the field names match the contract.

### 4. One LangGraph call

`scripts/hello_model.py` is one graph and one node. It asks for one upbeat sentence about a coffee shop. Pytest uses a fake model. A real run happens only after you put `OPENAI_API_KEY` in `.env`.

**Done when** pytest passes with no key, and the script prints one sentence after you add a key.

### 5. App, A2A, token

`app/main.py` creates the FastAPI app named `app`. `/health` returns a small status.

Mount the five A2A servers. For now each one returns JSON naming itself. `common/auth.py` requires the bearer token on `/a2a` and `/mcp`, compared with `secrets.compare_digest`. Health and agent cards stay open. `config/agents.yaml` points at `http://localhost:8000/a2a/<name>`. `vercel.json` allows 300 seconds.

**Done when** pytest shows health and the critic card open, a missing or wrong token as 401, and the right token getting the small JSON. The same checks work in the browser and with curl.

### 6. Copywriter and Critic

The skill file `agents/copywriter/skills/instagram-copywriting/SKILL.md` holds length, hashtags, and tone. Banned words come from the brief.

The Copywriter graph returns exactly 3 captions and, on a redo, changes only what the feedback asked for. The Critic graph scores tone, banned words, and topic, then the reply goes through `parse_verdict`. One format retry. `director/client.py` is the A2A client.

**Done when** fake-model tests pass with no network: three captions, the banned word in the prompt, a fenced verdict parsing, a broken verdict staying unapproved.

### 7. Director

`director/loop.py` calls agents only through the A2A client. One step is one call. `python -m director` runs until an outcome exists. `--skip-images` skips the Designer.

The same loop is on `POST /api/runs`, `GET /api/runs`, `GET /api/runs/{id}`, `POST /api/runs/{id}/next`, and `POST /api/runs/{id}/cancel`. Laptop storage is `.data/runs/`. These routes stay open until the website adds the passcode.

Tests use a fake client and do not really sleep. They cover one revision then approval, a stop at round 3 keeping the best version, an image redo that leaves captions alone, missing images still returning a timeline, a Notion error still returning a timeline, search failure still reaching the Copywriter, a bad verdict becoming `CRITIC_FORMAT_ERROR`, and the two retries.

**Done when** those tests pass.

### 8. MCP and the Project Manager

`mcp/notion_server.py` has one tool, `create_campaign_page`, mounted at `/mcp` in stateless mode, behind the bearer token. The Project Manager builds the timeline back from `launch_date` and calls that tool. A Notion failure still returns the timeline.

**Done when** a timeline from `2026-12-20` has no later due date, a fake Notion 401 still returns the timeline, a second save for the same `run_id` does not create a second page, and `/mcp` without a token is 401.

### 9. Website

`web/` is a Next.js app that exports static files. FastAPI serves them. Pages call `/api` on the same origin.

`POST /api/passcode` sets an httpOnly cookie. Every `/api/runs` route requires it.

Screens: passcode, new campaign, run in progress, results, past runs. One column on a phone. Warm paper, ink, one accent, a serif for headings. Progress calls `/next` until the run has an outcome.

**Done when** tests cover a wrong passcode, a right passcode, a 401 with no cookie, and one stepped run. The production build succeeds. In the browser the four screens work at phone width, and the page source has no key.

### 10. Designer

The Designer writes the image prompt, calls OpenAI, uploads the bytes to Blob, and returns links and prompts. One safer retry, then an empty list. The file name includes `run_id` and round.

**Done when** fake tests pass. A real link opens when you choose to spend an image call. A forced failure is `IMAGES_MISSING` with the captions kept. An image redo leaves the captions unchanged.

### 11. Strategist and one full run

The Strategist calls Tavily and returns 3 to 5 sourced trends, or `SEARCH_UNAVAILABLE`. The Director now uses the full order.

**Done when** fake search success and failure pass. One real run opens real trend links and ends on a Notion page with captions, an image, and a timeline.

### 12. Deploy

One Vercel project. The build exports the website, then publishes FastAPI. You type the secrets. `PUBLIC_URL` is `https://<project>.vercel.app`. Connect one public Blob store. Agent addresses on the server use `PUBLIC_URL`.

**Done when** health and the critic card open, a tokenless call is 401, the passcode screen loads, and a banned-word run finishes. A new env var is followed by a new deploy.

### 13. Close the project

Tests fail each agent and expect the matching outcome. The saved run keeps replies, verdicts, timings, and cost. The command line prints outcome, rounds, seconds, and links.

The README covers what it does, the layout, the venv, local running, deploy, the passcode, the verdict, and the outcome codes. Then search the repo and git history for keys.

**Done when** the failure tests pass, a phone can finish a campaign, the page source has no keys, and the search finds nothing.

## Left out

Social posting, accounts, saved brand kits, video, carousels, languages other than English, image editing, AWS, and a separate Vercel project per agent.
