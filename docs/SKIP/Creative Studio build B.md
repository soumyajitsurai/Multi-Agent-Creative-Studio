# Creative Studio — build B

Website first. You can open the four screens before any agent exists. The agents, A2A, and MCP are filled in after that.

Version A is the other guide. It builds the agents before the website. The finished app is the same in both.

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
  fake/runs.json
  tests/
```

## Steps

### 1. Folder, virtual environment, requirements

Create `creative-studio/` next to this guide. `git init`. Ignore `.env`, `.env.local`, `.venv/`, `.vercel/`, `.data/`, `__pycache__/`, `.pytest_cache/`, `node_modules/`, `web/out/`, `web/.next/`, and `.DS_Store`.

```
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Install `fastapi`, `uvicorn`, `pydantic`, `python-dotenv`, `pyyaml`, `httpx`, `langgraph`, `langchain-core`, `langchain-openai`, `a2a-sdk[http-server]`, `fastmcp`, `openai`, `vercel`, and `pytest`. Pin the installed versions into `requirements.txt`. `requirements-dev.txt` is `-r requirements.txt` plus `pytest`.

`.env.example` lists the setting names. Values are empty except `TEXT_MODEL=gpt-4o-mini`, `IMAGE_COUNT=1`, and `PUBLIC_URL=http://localhost:8000`.

**Done when** Python in the venv is 3.12, the requirements are pinned, one pytest passes, and `git status` does not list `.env`.

### 2. The website on fake campaigns

`app/main.py` is a FastAPI app named `app`. `/health` is open. `web/` is a Next.js app that exports static files, and FastAPI serves them.

`fake/runs.json` holds two finished campaigns and one in progress. The pages read it through `GET /api/runs` and `GET /api/runs/{id}` until real agents exist. `POST /api/passcode` checks `APP_PASSCODE` and sets an httpOnly cookie. Every `/api/runs` route requires that cookie.

Screens, one column on a phone:

- Passcode
- New campaign: brand, product, audience, voice, banned words, launch date, image count. Labels sit outside the fields
- Run in progress: one row per agent, the round, the last Critic feedback, Cancel
- Results: trends, three captions with Copy, images, verdict and scores, Open in Notion, Edit and rerun
- Past runs: brand, outcome, cost

Look: warm paper, ink, one accent, a serif for headings.

**Done when** a wrong passcode is refused, a right one shows the form, all four screens work, they still work at phone width, and the page source has no key. No model is called.

Library calls for LangGraph, A2A, MCP, and Blob are already in `docs/library-notes.md`, next to these guides. Later steps copy those calls.

### 3. Verdict, then one LangGraph call

`common/contract.py` holds the verdict model and `parse_verdict`. Tests cover a good approval, a good revision, a fenced JSON object, a missing field, a bad score, an unknown verdict, an approval that still asks for a redo, and plain text.

Then `scripts/hello_model.py`: one graph, one node, one sentence about a coffee shop. Pytest uses a fake model.

**Done when** the verdict tests pass and, after you add `OPENAI_API_KEY` to `.env` yourself, the script prints one sentence.

### 4. A2A on the same app

Mount `/a2a/strategist`, `/a2a/copywriter`, `/a2a/designer`, `/a2a/critic`, and `/a2a/pm`. Each returns a small JSON object naming itself and serves an open agent card. Bearer token on `/a2a` and `/mcp`, compared with `secrets.compare_digest`. `config/agents.yaml` points at localhost. `vercel.json` allows 300 seconds.

The website stays on fake data.

**Done when** health and the critic card are open, a missing or wrong token is 401, and the passcode screens still work.

### 5. Copywriter, Critic, and the Director

The skill file holds length, hashtags, and tone. Banned words come from the brief. The Copywriter returns exactly 3 captions. The Critic's text goes through `parse_verdict`, with one format retry. `director/client.py` is the A2A client. `director/loop.py` is the state machine: one step, one call, stop at 3 rounds, keep the best version.

Point the website's Start and progress page at `POST /api/runs` and `POST /api/runs/{id}/next`. Strategist, Designer, and Project Manager can return quiet valid placeholders so a text run can reach `APPROVED`. `--skip-images` does the same on the command line.

Tests use fakes for the revision loop, the round-3 stop, a bad verdict, and the retries. They do not sleep for real.

**Done when** a budget coffee shop brief that bans "cheap" shows `NEEDS_REVISION`, then `APPROVED`, on the progress page without a reload. Cancel works. Pytest passes with no network.

### 6. MCP and the Project Manager

Mount FastMCP at `/mcp` with `create_campaign_page`, stateless, behind the bearer token. The Project Manager builds the timeline back from the launch date and calls the tool. The progress page shows the timeline, and Results can open the Notion link when there is one.

**Done when** a fake timeline from `2026-12-20` has no later due date, a fake Notion failure still shows the timeline and ends as `NOTION_SYNC_FAILED`, a repeat save does not create a second page, and `/mcp` without a token is 401.

### 7. Designer

The Designer writes the prompt, calls OpenAI, uploads to Blob, and returns links. One safer retry, then an empty list and `IMAGES_MISSING`. The file name includes `run_id` and round. The progress page shows the image after this step. `--skip-images` still skips it.

**Done when** fake image tests pass. A real link opens when you spend one image call. An image redo leaves the captions unchanged.

### 8. Strategist and one full run

The Strategist calls Tavily and returns sourced trends, or `SEARCH_UNAVAILABLE`. The website's order is now the full order. Results shows the trends.

**Done when** fake search success and failure pass, and one real run ends on a Notion page with trends, captions, an image, and a timeline.

### 9. Deploy

One Vercel project. The build exports the website, then publishes FastAPI. You type the secrets. `PUBLIC_URL` is `https://<project>.vercel.app`. Connect one public Blob store. Agent addresses on the server use `PUBLIC_URL`.

**Done when** the passcode works on that domain, a tokenless A2A call is 401, and a banned-word run finishes. A new env var is followed by a new deploy.

### 10. Close the project

Tests fail each agent and expect the matching outcome. The saved run keeps replies, verdicts, timings, and cost. The command line prints outcome, rounds, seconds, and links.

The README covers what it does, the layout, the venv, local running, deploy, the passcode, the verdict, and the outcome codes. Then search the repo and git history for keys.

**Done when** the failure tests pass, a phone can finish a campaign, the page source has no keys, and the search finds nothing.

## Left out

Social posting, accounts, saved brand kits, video, carousels, languages other than English, image editing, AWS, and a separate Vercel project per agent.
