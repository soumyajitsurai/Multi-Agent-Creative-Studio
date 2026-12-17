# Creative Studio — Vercel build playbook

Dec 16, 2026

This file records the Vercel build as it stands. The step-by-step script is `docs/Creative Studio practice prompts.md`. The running app is one FastAPI process.

## Product

A person opens the site, enters a passcode, then one brief, and gets a campaign they can review: 3 to 5 sourced trends, exactly 3 captions, images, and a dated timeline on a Notion page. They do not answer questions in the middle of a run. Fewer than 3 sourced trends counts as a failed search, and the Copywriter continues from the brief.

The same loop runs from the command line. `--skip-images` skips the Designer. The last line is one outcome code, the round, and the seconds.

Six roles do the work. The Director is the only one that decides the order. The others never call each other.

| Role | Job |
| --- | --- |
| Director | Runs the order, reads the Critic in code, stops after 5 rounds, writes the run report |
| Strategist | 3 to 5 sourced insights and a tone taken from the brief. Fewer than 3 is `SEARCH_UNAVAILABLE` |
| Copywriter | Exactly 3 captions. A hashtag-only line is folded onto the caption above it. Style rules live in a skill file. Banned words come from the brief |
| Designer | Images only after captions are approved. The prompt bans real faces, other brands' logos, and text. Returns links, never picture bytes |
| Critic | One JSON verdict: `APPROVED` or `NEEDS_REVISION` |
| Project Manager | Timeline working back from the launch date, then one Notion page |

Code decides what happens next. An invalid Critic reply is never treated as approval.

**In this build:** one FastAPI app that serves the website, the five specialists, and the Notion tool. Vercel Blob holds the images. The website pauses for a person before the Notion page is created. When `DATABASE_URL` is set, the campaign and its estimate are Postgres rows.

**Left out:** posting to social networks, user accounts, saved brand kits, video, carousels, languages other than English, and image editing.

## One project

The Vercel project is `creative-studio`, on the team Soumyajit Surai's projects. The live address is `https://creative-studio-two-xi.vercel.app`.

The site is a Next.js static export in `web/out`. FastAPI serves that folder. The specialists are A2A mounts on the same app, at `/a2a/<name>`. Tests replace any specialist with a fake client.

A full run takes minutes, so the site saves the run after each specialist and calls `POST /api/runs/{id}/next` for the next step. `vercel.json` sets `maxDuration` to 300 on `app/main.py`.

When `DATABASE_URL` is set, each campaign is one row in `runs` and the estimate is one row in `campaign_cost`. A new server reads the same campaign. When that setting is empty, the laptop uses `.data/runs/` and Vercel uses `/tmp/creative-studio-runs/` on that instance.

The Notion write is the MCP tool `create_campaign_page`, mounted at `/mcp`. The Project Manager calls it with the bearer token.

The browser talks only to this app. The passcode is checked on the server. API keys do not appear in page source.

## Decisions

| Topic | What shipped |
| --- | --- |
| Host | One Vercel project. FastAPI is the function. Next.js is a static export |
| Who calls whom | The Director calls specialists over A2A. Specialists do not call each other |
| Where the loop lives | `director/loop.py`. The site and `python -m director` both use it |
| Long runs | `POST /api/runs/{id}/next` performs one specialist call and saves the run |
| Text model | `gpt-4o-mini`, from `TEXT_MODEL` |
| Images | OpenAI image API. `IMAGE_MODEL`, `IMAGE_QUALITY`, and `IMAGE_COUNT` |
| Image storage | Vercel Blob, public links, `campaigns/<run_id>/<round>-<n>.png` |
| Run storage | Postgres `runs` and `campaign_cost` when `DATABASE_URL` is set. Otherwise `.data/runs/<id>.json` on the laptop and `/tmp/creative-studio-runs/` on Vercel |
| Search | Tavily, 30 second timeout. Failure, a missing key, or fewer than 3 sourced results returns `SEARCH_UNAVAILABLE` and the run continues |
| Notion | `create_campaign_page`. The page opens with Needs review |
| Site auth | `APP_PASSCODE` is compared in constant time and sets an httpOnly cookie named `passcode`. `/api/runs` checks it. The passcode is not the agent token |
| Agent auth | `AGENT_TOKEN` on `/a2a` and `/mcp`. Cards and `/health` stay open |
| Tests | pytest with fakes, from the project folder, with `OPENAI_API_KEY` and `DATABASE_URL` unset. The list is `docs/Testing/Creative Studio testing.md` |
| Rounds | 5. Practice prompt 19 said 3. The running cap is `ROUND_CAP = 5` |
| Images | The form stores `image_count` as 1. The Designer reads `IMAGE_COUNT` from the environment, and that setting stays 1 |

## How a run moves

```
brief
  → Strategist
  → Copywriter
  → Critic
       NEEDS_REVISION, redo=copy  → Copywriter again
       APPROVED                   → Designer
  → Critic
       NEEDS_REVISION, redo=image → Designer again
       NEEDS_REVISION, redo=both  → Copywriter, then Designer
       APPROVED                   → Review
Person approves                → Project Manager → Notion
```

After 5 rounds the run keeps the highest-scoring version, sets `MAX_REVISIONS_REACHED`, and stays on review. The Project Manager does not run. An unparsed Critic reply does not spend a round. Approve is shown only when the Critic accepted the work, the image step succeeded or was skipped, and no caption contains a banned word. At round 5, Send back is hidden.

The Designer does not run until the Critic has approved the captions, unless a later verdict asks for an image redo. On an image redo, captions stay as they are.

Search failure is not a failed run. A missing key, an HTTP error, or fewer than 3 results with both text and a URL returns `SEARCH_UNAVAILABLE` and empty lists. The Copywriter works from the brief.

If image generation fails, the Designer tries once more with a safer description. If that fails, the run stays on review with the captions and ends as `IMAGES_MISSING`. The timeline is not requested.

If Notion fails, the timeline still comes back and the run ends as `NOTION_SYNC_FAILED`.

`AGENT_TIMEOUT`, `AGENT_ERROR`, `BAD_REPLY`, and `CRITIC_FORMAT_ERROR` stop the run. The Project Manager does not run after those.

When a person approves and the Project Manager finishes, the outcome is `NOTION_SYNC_FAILED` if Notion failed, otherwise `APPROVED`. `IMAGES_MISSING` and `MAX_REVISIONS_REACHED` stop on review and do not call the Project Manager.

## Contracts

Each specialist receives one JSON object and returns one JSON object. Addresses are in `config/agents.yaml`.

| Specialist | Request | Reply |
| --- | --- | --- |
| Strategist | `run_id`, `brief` | 3 to 5 insights, each with text and a URL, plus `tone` and `sources`. On failure: `status` `SEARCH_UNAVAILABLE` and empty lists |
| Copywriter | `run_id`, `round`, `brief`, `insights`, `tone`, `feedback` (empty on round 1) | `captions`, exactly 3 strings. A hashtag-only line folds onto the caption above it. One retry if the count is still wrong |
| Designer | `run_id`, `round`, `brief`, `captions`, `feedback` | `images`: `{url, prompt}`. `url` is a Blob link. Empty list plus `error` when generation fails |
| Critic | `run_id`, `round`, `brief`, `captions`, `images` | The verdict below |
| Project Manager | `run_id`, `brief`, `captions`, `images`, `launch_date`, `created_at` | `timeline` (`task`, `owner`, `due`), and `notion_page_url` or `notion_error` |

### Critic verdict

```json
{
  "verdict": "NEEDS_REVISION",
  "redo": "copy",
  "scores": {"on_brief": 3, "brand_voice": 2, "image_match": 4},
  "feedback": "Caption 2 uses the banned word cheap."
}
```

- `verdict`: `APPROVED` or `NEEDS_REVISION`
- `redo`: `copy`, `image`, `both`, or `none`. `APPROVED` pairs with `none`. `NEEDS_REVISION` pairs with `copy`, `image`, or `both`
- `scores`: whole numbers 1 to 5. A score of exactly 0 is stored as 1
- `feedback`: one sentence under 300 characters. Notes sent as an object are joined into that sentence

`parse_verdict` accepts that object, including inside a JSON fence. The four redo words are accepted in any case. The Critic is called once more on a format error, unless the reply approved the work and also asked for a rewrite. A second bad reply ends the run as `CRITIC_FORMAT_ERROR`.

### Notion

`create_campaign_page(title, brief, captions, image_urls, timeline, run_id)` returns `{page_url}` or `{error}`. The page is a child of `NOTION_PARENT_PAGE_ID`. The body is Needs review, Brief, Captions, Image, and Timeline, earliest date first. The title is the brand, or the product, then the local time. A second call reuses a page only when that page contains this `run_id`.

### Timeouts

The A2A client waits up to 300 seconds. The Tavily call waits 30 seconds. The Vercel function allows 300 seconds. A `TimeoutError` is retried after 2 seconds and again after 5 seconds, then the outcome is `AGENT_TIMEOUT`. Any other exception from a specialist is `AGENT_ERROR`.

## Repo

```
app/                 FastAPI app, run routes, agent mounts
web/                 Next.js site. Build output is web/out
director/            loop, A2A client, python -m director
agents/strategist
agents/copywriter    graph plus skills/instagram-copywriting/SKILL.md
agents/designer
agents/critic
agents/pm
notion/              FastMCP server
common/              auth, verdict contract, public URL, cost estimate
config/agents.yaml
tests/
docs/                HLD, PRD, BRD, testing, wireframes, interface, issues
```

## Website

Screens: passcode, new campaign, progress, review, results, past runs. Layouts are in `docs/UI-UX/Creative Studio wireframes.md`. Colors are in `docs/interface.md`: soft gray page, charcoal type, plum accent, white cards. One top bar shows the wordmark and a status pill: Locked, Ready, Running, Review, the outcome, or Archive. The step track uses a compass, a pen, a picture, a star, and a clipboard. Below 800 pixels the two columns stack.

**Passcode.** A centered card. A wrong code returns 401 and sets no cookie. A right code sets the httpOnly cookie and opens the brief. `/api/runs` checks the cookie. `/health` and the agent cards stay open.

**New campaign.** The pill says Ready. The brief is on the left: brand, product, audience (a text area), voice, banned words, launch date, and Images locked at 1. Labels sit outside the fields. The right side stays empty until a run finishes. Start opens progress. Past runs opens the archive.

**Progress.** The pill says Running. A step track lists Strategist, Copywriter, Designer, Critic, and Project Manager. The brief is read-only. The last Critic feedback sits under it, or "None yet." The page calls `/next` until the run reaches review, finishes, or is cancelled. Cancel posts to `/api/runs/{id}/cancel`. The current step finishes, then Results says cancelled.

**Review.** The pill says Review. The picture sits above the captions. Approve creates the Notion page, and it is hidden unless the Critic accepted the work. A note can send the same campaign back to the Copywriter or the Designer while the round is still under 5. Edit and rerun starts a fresh campaign.

**Results.** The title is the brand. The track is marked done. The left side is the locked brief, the three scores, the last feedback, Open in Notion, Edit and rerun, and Past runs. Open in Notion is disabled when there is no page URL. The right side is the image, then the three captions with Copy, then the trends. An empty piece says "None yet."

**Past runs.** The pill says Archive. The headings are Brand, Result, and Estimate. A measured total shows as dollars and the word estimate. A missing or zero total shows a dash. A row opens that run. New campaign clears the form. An empty list says "No runs yet." Search is not included in the estimate.

## Secrets

Names only. Values go in `.env` on the laptop and in the Vercel project's environment. They are not written into code, tests, docs, or logs.

| Name | Used by |
| --- | --- |
| `OPENAI_API_KEY` | Copywriter, Critic, Designer |
| `TEXT_MODEL` | Text calls |
| `IMAGE_MODEL`, `IMAGE_QUALITY`, `IMAGE_COUNT` | Designer |
| `SEARCH_API_KEY` | Strategist |
| `BLOB_READ_WRITE_TOKEN` | Designer uploads |
| `NOTION_TOKEN`, `NOTION_PARENT_PAGE_ID` | Notion tool |
| `AGENT_TOKEN` | `/a2a` and `/mcp`. The app will not start without it |
| `APP_PASSCODE` | The site |
| `PUBLIC_URL` | `http://localhost:8000` on the laptop. On Vercel, leave it unset or pointing at localhost. Production then uses the public domain, not the unique deployment host |
| `DATABASE_URL` | The Neon connection string. Empty on a laptop that should keep `.data/runs` |

`.env`, `.env.local`, `.data/`, `.vercel/`, and `web/out/` stay gitignored.

## What the prompts built

Prompts 1 through 34 are in the app: the verdict contract, the five agents, the loop, the command line, the run routes, the Notion tool, the passcode, the website, the Designer, and the Strategist. A secret scan of the shared project files found no pasted keys.

The live production deploy has the runtime settings. A deployment created before those settings still returns 500. Use `https://creative-studio-two-xi.vercel.app`. That address opens the passcode screen. A unique deployment host asks for a Vercel sign-in.

## Deploy rules

- Preview deploys are for checking a change. The shared address is the production domain above.
- After adding an environment variable, deploy again. A running deployment keeps the settings it was published with.
- `web/out` must be built before a deploy. It is gitignored, and FastAPI serves it only when the folder is present.
- Do not deploy, call a paid model, or commit unless that step was asked for.
- Secrets are typed by hand. Docs use the setting names.

## Acceptance

The checks below are in the pytest suite. `docs/Testing/Creative Studio testing.md` lists each one and the three live campaigns: Harbor Coffee, Northwind Tea, and Rivermark Cola.

| Check | Where it stands |
| --- | --- |
| A banned word is revised, then the run can end `APPROVED` | Covered by the Critic prompt and the loop tests |
| An image link opens, and the reply includes its prompt | Designer returns `{url, prompt}` |
| An image redo leaves captions unchanged | Loop test |
| Image failure ends as `IMAGES_MISSING` and stays on review | Loop test |
| A bad Critic reply retries once, then `CRITIC_FORMAT_ERROR` | Loop test. An approval that also asks for a rewrite is returned without that retry |
| A Critic that never approves stops at round 5 | `MAX_REVISIONS_REACHED` |
| Search failure, or fewer than 3 sourced results, returns `SEARCH_UNAVAILABLE` and the run continues | Strategist HTTP 500 test and the loop test. The fewer-than-3 path is in the Strategist code |
| A Notion failure returns the timeline and `NOTION_SYNC_FAILED` | Loop test |
| A visitor with no passcode cannot start or read a run | Passcode tests. `/health` and agent cards stay open |
| One Notion page holds the brief, captions, images, and timeline | Notion tool |

## Still open

**Five revisions can skip the image.** If the Critic rejects the captions on all five rounds, the Designer does not run.

**The Designer reads `IMAGE_COUNT` from the environment.** The form stores 1 and does not offer another count. The default in `.env.example` is 1.

**The Critic's image score is unmeasured.** `image_match` is stored. No run set has checked whether that score on `gpt-4o-mini` matches a person's judgment.

**The under-$0.50 target is unmeasured.** Past runs shows an estimate. It is not the provider's bill. Search is not included.

## Related documents

- `docs/Creative Studio practice prompts.md`
- `docs/Architecture/Creative Studio high-level design (HLD).md`
- `docs/PRD/Creative Studio product requirements (PRD).md`
- `docs/BRD/Creative Studio business requirements (BRD).md`
- `docs/Testing/Creative Studio testing.md`
- `docs/UI-UX/Creative Studio wireframes.md`
- `docs/interface.md`
- `docs/issues.md`
- `README.md`
