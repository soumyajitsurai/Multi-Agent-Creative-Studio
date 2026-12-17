# Creative Studio: high-level design

Dec 16, 2026 · @Soumyajit Surai

The practice prompts and the running app describe one FastAPI application. The Director, five specialists, the Notion tool, and the website all live in that process.

## Purpose and scope

**Purpose.** Turn one campaign brief into captions, images, and a launch timeline a person can review on a Notion page.

**In this build:** one brief per run; sourced trends; exactly three captions; images after the captions pass; a Critic whose verdict the code reads; a revision loop; a timeline written to Notion; a passcode-gated website; the same loop from the command line.

**Left out:** posting to social networks, user accounts, saved brand kits, video, carousels, languages other than English, and image editing.

**Design goals:**

1. The Critic's verdict is machine-readable. Code decides the next step.
2. Each specialist still has one request and reply shape, so a test can replace it with a fake.
3. A failure ends as one named outcome. An invalid verdict is never treated as approval.
4. Secrets stay in `.env` and in the Vercel project settings. They are not written into the repo.
5. A demo run stays small: one image unless the brief asks for more.

## System overview

![Creative Studio. The Director calls each specialist. A person approves before the Notion page. The campaign is stored in Postgres.](architecture.png)

One FastAPI app serves the website, the run API, five A2A agents, and the Notion tool. The Director is the only caller. Specialists do not call each other.

The browser talks only to this app. A run is too long for one request, so the site saves the run after each specialist and calls `POST /api/runs/{id}/next` for the next step. Each of those calls does one specialist.

On a laptop the app listens at `http://localhost:8000`. On Vercel the same app is the function in `app/main.py`, with `maxDuration` 300. `PUBLIC_URL` stays `http://localhost:8000` in the local env file. When that value is empty or still points at localhost, a production or preview deploy calls `https://<VERCEL_PROJECT_PRODUCTION_URL>`. That is the public domain. The unique `VERCEL_URL` host answers with a login redirect, so a call there never reaches the agent. A preview deploy uses that same public domain when it is set.

## Integrations

![Integration architecture. The browser talks only to this app. Campaigns are stored in Neon. Each outside system has its own key.](integration-architecture.png)

The passcode cookie guards the run routes. The Director calls the agents with the bearer token. OpenAI serves text and images. Tavily serves search. The Blob store holds the pictures. Notion receives the campaign page. When `DATABASE_URL` is set, the campaign record is one row in Postgres. A new server reads that same row.

## Components

| Component | Responsibility | How it runs | What it calls |
| --- | --- | --- | --- |
| Website | Passcode, brief, progress, results, past runs | Next.js static export in `web/out`, served by FastAPI | `POST /api/passcode` and `/api/runs` |
| Director | Order of work, verdict check, revision cap, run record | `director/loop.py`. The site calls one step at a time. `python -m director` runs until an outcome exists | A2A client in `director/client.py` |
| Brand Strategist | 3 to 5 sourced insights and a tone | LangGraph at `/a2a/strategist` | Tavily `https://api.tavily.com` with `SEARCH_API_KEY` |
| Copywriter | Exactly three captions. Style rules live in a skill file | LangGraph at `/a2a/copywriter` | `ChatOpenAI` with `TEXT_MODEL` |
| Designer | Image prompt, images, public links | LangGraph at `/a2a/designer` | OpenAI image API (`IMAGE_MODEL`, `IMAGE_QUALITY`, `IMAGE_COUNT`) and Vercel Blob |
| Critic | Scores the work and returns the verdict | LangGraph at `/a2a/critic` | `ChatOpenAI` with `TEXT_MODEL` |
| Project Manager | Timeline from the launch date, then the Notion page | LangGraph at `/a2a/pm` | Notion tool at `/mcp/` |
| Notion tool | One tool, `create_campaign_page` | FastMCP server named `notion`, mounted at `/mcp` | Notion API. Parent page is `NOTION_PARENT_PAGE_ID` |

`TEXT_MODEL` is `gpt-4o-mini`. The image model and quality are settings. The Copywriter skill file is `agents/copywriter/skills/instagram-copywriting/SKILL.md`. Banned words live on the brief, not in that file.

## Main flow

1. Strategist. On success the run keeps the insights and tone. On failure the reply is `SEARCH_UNAVAILABLE` with empty lists, and the Copywriter continues from the brief.
2. Copy lane. Copywriter, then Critic. `redo` of `copy` runs the Copywriter again.
3. When the Critic approves the captions, the lane switches to image. The Designer runs, then the Critic reviews the images. `--skip-images` never calls the Designer.
4. `redo` of `image` reruns the Designer and leaves the captions as they are. `redo` of `both` reruns the Copywriter and the Designer.
5. Review. The Critic's verdict is shown to the person. Approve is available only when that verdict is `APPROVED`. Approve is what calls the Project Manager.
6. Project Manager. It builds the timeline, then creates the Notion page. The run is finished.

The running cap is 5 rounds (`ROUND_CAP` in `director/loop.py`). Practice prompt 19 said 3. At the cap the loop keeps the highest-scoring version and sets `MAX_REVISIONS_REACHED`. The Project Manager does not run, because the Critic did not approve. An unparsed Critic reply does not spend a round: the Critic is asked once more, then the run ends as `CRITIC_FORMAT_ERROR`.

Images are requested only after the Critic has approved the captions, or when a later verdict asks for an image redo.

## Interfaces and contracts

**Transport.** Each specialist is an A2A server. The card is at `/a2a/<name>/.well-known/agent-card.json` and is open. A POST needs `Authorization: Bearer <AGENT_TOKEN>`. Addresses live in `config/agents.yaml` as `http://localhost:8000/a2a/<name>`. The client rewrites a localhost address onto the public base when the app is on Vercel. The body is one JSON object. The reply is one JSON object.

**Passcode.** `POST /api/passcode` compares the body with `APP_PASSCODE` using a constant-time compare. A match sets an httpOnly cookie named `passcode`. Every `/api/runs` route returns 401 without that cookie. `/health` and the agent cards stay open. The passcode is not the agent token.

**Runs.** `POST /api/runs` creates a run. `POST /api/runs/{id}/next` performs one specialist call and saves the run. `POST /api/runs/{id}/cancel` marks it cancelled. `GET /health` returns `{"status": "ok"}`.

| Agent | Request | Reply |
| --- | --- | --- |
| Strategist | `run_id`, `brief` | `insights` (up to 5, each with text and a URL), `tone`, `sources`. On failure: `status` `SEARCH_UNAVAILABLE` and empty lists |
| Copywriter | `run_id`, `round`, `brief`, `insights`, `tone`, `feedback` (empty on round 1) | `captions`, exactly 3 strings. A hashtag-only line is folded onto the caption above it. One retry if the count is still wrong |
| Designer | `run_id`, `round`, `brief`, `captions`, `feedback` | `images`: `{url, prompt}`. No image bytes. On failure: an empty list and `error` |
| Critic | `run_id`, `round`, `brief`, `captions`, `images` | The verdict object |
| Project Manager | `run_id`, `brief`, `captions`, `images`, `launch_date`, `created_at` | `timeline` (task, owner, due), `notion_page_url` or `notion_error` |

**Verdict.** One JSON object, including a JSON fence. `verdict` is `APPROVED` or `NEEDS_REVISION`. `redo` is exactly `copy`, `image`, `both`, or `none`. Those four words are accepted in any case, including extra spaces. `APPROVED` pairs with `none`. `NEEDS_REVISION` pairs with `copy`, `image`, or `both`. Scores are whole numbers from 1 to 5. A score of exactly 0 is stored as 1. `feedback` is one sentence under 300 characters. If the model sends feedback as notes, the notes are joined into one sentence. Anything else is a format error. The Critic is called once more with that error, unless the reply approved the work and also asked for a rewrite, which is returned immediately. A second bad reply ends the run as `CRITIC_FORMAT_ERROR`.

**Notion tool.** `create_campaign_page(title, brief, captions, image_urls, timeline, run_id)` returns `{page_url}` or `{error}`. The page is a child of `NOTION_PARENT_PAGE_ID`. The body is Needs review, then Brief, Captions, Image, and Timeline. Timeline items are earliest first: Prepare the images, Review the captions, Schedule the posts, Publish the campaign. The title is the brand, or the product, then the local time, as in `Campus Shoes — 2026-12-16 00:14`. A second call reuses a page only when that page's body contains this `run_id`.

## Data and storage

| Data | Where | Who writes it |
| --- | --- | --- |
| Run report | Postgres table `runs` when `DATABASE_URL` is set. Otherwise `.data/runs/<run_id>.json` on the laptop, and `/tmp/creative-studio-runs/<run_id>.json` on Vercel | Director, through the run routes |
| Images | Vercel Blob, public, `campaigns/<run_id>/<round>-<n>.png` | Designer. A retry overwrites the same name. The campaign record stores the public link |
| Campaign page | Notion, under the parent page | Project Manager through `/mcp/` |
| Secrets | Git-ignored `.env` locally. Vercel environment settings in the cloud | A person. The app reads the names and does not print the values |

The run report keeps the brief, each step's reply, verdict, seconds, and cost. It also keeps the Critic's comments for the Copywriter and the Designer, one list each, in the order they were given. The cost is an estimate: writing from the text-token rates, and the picture from the image-token rates. Search is not included. A reply with no usage stores 0 for that step. The same total is also one row in `campaign_cost`, keyed by the run id.

When `DATABASE_URL` is set, each campaign is one row: the run id, the time it was last saved, and the campaign document. A new server reads that same row. When the connection is empty, the laptop keeps `.data/runs` and Vercel keeps a file under `/tmp` on that instance. The Blob store is public-only, so a private file is rejected and pictures stay public links inside the document.

## Security

- `/a2a` and `/mcp` require the bearer token. The app refuses to start when `AGENT_TOKEN` is empty.
- `/api/runs` requires the passcode cookie.
- `/health` and agent cards are open.
- Keys are setting names in `.env.example`. Values stay out of git.
- Search results are findings. The Director's order is code, so a web page cannot choose the next agent.
- The Notion page is created as Needs review. The app does not post to a social network.
- The image prompt bans real faces, other brands' logos, and text in the picture. One safer retry, then an empty image list.

## Reliability

| Failure | What the code does | Outcome |
| --- | --- | --- |
| Specialist times out | Retry after 2 seconds, then after 5 seconds | `AGENT_TIMEOUT` |
| Specialist raises | Stop | `AGENT_ERROR` |
| Reply has the wrong shape | Stop | `BAD_REPLY` |
| Critic verdict still invalid after one retry | Stop. The round is not spent | `CRITIC_FORMAT_ERROR` |
| Critic approves the finished run | Pause on the review screen | Stage stays `review` until a person approves |
| Person approves | Call the Project Manager | `APPROVED`, or `NOTION_SYNC_FAILED` if the page write fails |
| Round 5 ends without approval | Keep the highest-scoring version. Do not call the Project Manager | `MAX_REVISIONS_REACHED` |
| Designer returns no images | Keep the captions. Stay on review. Do not call the Project Manager | `IMAGES_MISSING` |
| Notion write fails | Keep the timeline | `NOTION_SYNC_FAILED` |
| Search fails | Empty insights. Copywriter still runs | Run continues. The strategist reply is `SEARCH_UNAVAILABLE` |
| Person cancels | `run_status` becomes `cancelled`. Later `/next` calls do not advance it | No new outcome |

`APPROVED` is set only when the Critic approves and the image lane is done, or images were skipped.

## Guardrails

Each line below is a check the running app already makes. The persona is the part that owns the check.

### Person

- The passcode is compared with `APP_PASSCODE` in constant time. A match sets an httpOnly cookie named `passcode`. Every `/api/runs` route returns 401 without that cookie.
- Cancel sets `run_status` to `cancelled`. Later `/next` calls do not advance the run.
- The campaign page opens with Needs review. The app does not post to a social network.

### Website

- The browser talks only to this app. API keys stay on the server.
- The progress screen shows the brief as read-only fields.

### Director

- The Director is the only caller. Specialists do not call each other.
- Calls to `/a2a` and `/mcp` send `Authorization: Bearer <AGENT_TOKEN>`. The app refuses to start when `AGENT_TOKEN` is empty.
- The order of agents is code. A search result cannot choose the next agent.
- The verdict is read in code. An invalid verdict is never stored as `APPROVED`.
- A bad verdict is sent back to the Critic once. A second bad reply ends the run as `CRITIC_FORMAT_ERROR` and does not spend a round. An approval that also asks for a rewrite is returned immediately.
- The loop stops after 5 rounds, keeps the highest-scoring version, and sets `MAX_REVISIONS_REACHED`. The Project Manager runs only after a person approves a Critic verdict of `APPROVED`. Approve is refused when a caption contains a banned word from the brief. The Critic verdict stays as it is.
- From review, a person can send the same run back to the Copywriter or the Designer with a note, while the next round is still within 5. That request does not call an agent. Edit and rerun still starts a new run. The brief's image count is stored as 1.
- Images run only after the captions are approved, or when a later verdict asks for an image redo. An image redo leaves the captions as they are. `--skip-images` never calls the Designer.
- `APPROVED` is set only when the image lane is done, or images were skipped.
- A timeout, including an httpx timeout, retries after 2 seconds, then after 5 seconds, then ends as `AGENT_TIMEOUT`. A raised error ends as `AGENT_ERROR`. A reply in the wrong shape ends as `BAD_REPLY`.

### Brand Strategist

- Returns at most 5 insights, each with text and a URL.
- A search failure returns `SEARCH_UNAVAILABLE` and empty lists. The Copywriter continues from the brief.

### Copywriter

- Returns exactly 3 captions. A hashtag-only line is folded onto the caption above it. One retry if the count is still wrong.
- Banned words come from the brief. The skill file does not list them.
- Round 1 sends empty feedback. A redo includes the Critic's last feedback.

### Designer

- The image prompt bans real faces, other brands' logos, and text in the picture.
- One safer retry, then an empty image list. The run keeps the captions and ends as `IMAGES_MISSING`. The Project Manager does not run.
- The reply holds public links, not image bytes. A retry overwrites the same Blob name.

### Critic

- Scores tone, banned words, and whether the captions are on topic.
- `verdict` is `APPROVED` or `NEEDS_REVISION`. `redo` is `copy`, `image`, `both`, or `none`. `APPROVED` pairs with `none`.
- Scores are whole numbers from 1 to 5. A score of 0 is stored as 1. Feedback is one sentence under 300 characters.

### Project Manager

- Builds the timeline earliest first, then creates the Notion page.
- A Notion failure keeps the timeline and sets `NOTION_SYNC_FAILED`.
- A second call reuses a page only when that page's body contains this run's id.

### Notion tool

- Mounted at `/mcp` and requires the bearer token.
- One tool, `create_campaign_page`. The page is a child of `NOTION_PARENT_PAGE_ID` and opens with Needs review.

## Website

The site is a static Next.js export. FastAPI serves `web/out` at `/` when that folder exists.

Screens: passcode, new campaign, progress, review, results, past runs. The progress screen shows the brief as read-only fields in one row, then the Critic's last feedback. The five steps use a compass, a pen, a picture, a star, and a clipboard. The review screen shows the picture above the captions. Approve appears only when the Critic accepted the work, the image step succeeded or was skipped, the five rounds are not used up, and no caption contains a banned word. At round 5, Send back is hidden. Audience is a text area. Results show the same brief, the verdict, trends, captions, images, and the Notion link. Edit and rerun returns to an editable form. Past runs lists brand, result, and an estimate. A total above zero shows as dollars and the word estimate. A missing or zero total shows a dash.

Colors are in `docs/interface.md`: soft gray page, charcoal type, plum accent `#6d3558`, white cards. The wordmark is a plum circle with a white C.

Practice prompt 27 asked for warm paper, ink, and a serif. The built site uses the plum scheme.

## Deployment

One Vercel project, `creative-studio`, on the team Soumyajit Surai's projects. The live address is `https://creative-studio-two-xi.vercel.app`. The function is the FastAPI app. `web/out` is included with the function because that folder is gitignored.

Production and preview each have the runtime settings. When `PUBLIC_URL` is empty or still points at localhost, both production and preview call `https://creative-studio-two-xi.vercel.app`. A deployment URL from before those settings were added still starts without `AGENT_TOKEN` and returns 500. Use the live address.

The public address opens the passcode screen. A unique deployment host asks for a Vercel sign-in. The page does not answer "not modified" from the deploy package's frozen file date, so a reload gets the current page and its stylesheet.

## Repo layout

```
app/                 FastAPI app, run routes, agent mounts
web/                 Next.js site. Build output is web/out
director/            loop, A2A client, command line
agents/strategist
agents/copywriter    graph plus skills/instagram-copywriting/SKILL.md
agents/designer
agents/critic
agents/pm
notion/              FastMCP server
common/              auth, verdict contract, public URL, cost estimate
config/agents.yaml
tests/
docs/interface.md
docs/issues.md
docs/Testing/Creative Studio testing.md
docs/UI-UX/Creative Studio wireframes.md
docs/Creative Studio practice prompts.md
```

Tests run from the project folder with `env -u OPENAI_API_KEY -u DATABASE_URL python -m pytest -q`. They use fakes and do not call OpenAI.

## Decisions

| Topic | What the build uses |
| --- | --- |
| Host | One FastAPI app, local and on Vercel |
| Who calls whom | The Director calls specialists over A2A on the same app |
| Long runs | One specialist per `/next` call |
| Text model | `gpt-4o-mini` from `TEXT_MODEL` |
| Images | OpenAI image API, then a public Blob URL |
| Search | Tavily. Failure is `SEARCH_UNAVAILABLE` |
| Notion | Own MCP tool, `create_campaign_page` |
| Site auth | One shared passcode, httpOnly cookie |
| Rounds | 5 in the running loop |
| Message format | One JSON object per request and reply |

## Still open

**The cost is an estimate.** Past runs shows the campaign total as dollars and the word estimate. The same total is one row in `campaign_cost`. It is not the provider’s bill. Search is not included.

**Five revisions can skip the image.** If the Critic rejects the captions on all five rounds, the Designer does not run.

**The command line still auto-approves.** `python -m director` accepts a clean Critic verdict and does not scan captions for a banned word.
