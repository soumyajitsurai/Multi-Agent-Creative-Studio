# Creative Studio

Creative Studio turns one campaign brief into captions, one image, and a launch timeline. A person enters the brand, product, audience, voice, banned words, and launch date. The image count is fixed at 1. Five agents then work in order: Strategist, Copywriter, Designer, Critic, and Project Manager. The Critic can send copy or the image back for another round, up to five rounds. On the website, a person approves the campaign before the Project Manager creates the Notion page. The command line accepts a clean Critic verdict on its own.

This is one application. One FastAPI process serves the website, the run API, the five agents, and the Notion tool.

## Layout

| Path | Role |
| --- | --- |
| `app/main.py` | The FastAPI app. Serves `/health`, the passcode, the runs API, and the built website. |
| `web/` | The Next.js site. `npm run build` writes static files to `web/out`. FastAPI serves that folder. |
| `director/` | The loop that calls one agent at a time, and the command line `python -m director`. |
| `agents/strategist` | Searches for 3 to 5 sourced insights and a tone. |
| `agents/copywriter` | Writes exactly three captions. |
| `agents/critic` | Scores the work and returns a verdict. |
| `agents/designer` | Builds an image prompt, generates the images, and stores them. |
| `agents/pm` | Builds the timeline and creates the Notion page. |
| `notion/` | The Notion tool, mounted at `/mcp`. |
| `common/` | The bearer-token check, the passcode check, the verdict contract, the public site address, and the cost estimate. |
| `config/agents.yaml` | Local URLs for the five agents. |
| `.data/runs/` | Saved runs when `DATABASE_URL` is empty. One JSON file per run. |

`/health` and each agent card (`/a2a/<name>/.well-known/agent-card.json`) are open. Calls to `/a2a` and `/mcp` need `Authorization: Bearer <AGENT_TOKEN>`. Calls to `/api/runs` need the passcode cookie.

## Create the virtual environment

Use Python 3.12 from Homebrew or python.org. Do not use Anaconda, Miniconda, or conda.

From this folder:

```bash
/opt/homebrew/bin/python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

`requirements-dev.txt` installs the app packages and pytest. After the venv is created, `pyvenv.cfg` should show a Homebrew or python.org path for `home` and `executable`.

Install Node.js, then build the site once:

```bash
cd web
npm install
npm run build
cd ..
```

## Run it locally

Copy the setting names into a local env file and fill the empty ones yourself. Do not commit that file.

```bash
cp .env.example .env
```

Set these names in `.env`:

| Name | What it is |
| --- | --- |
| `OPENAI_API_KEY` | Your OpenAI key. Used by the Copywriter, Critic, and Designer. |
| `TEXT_MODEL` | The text model. The example file sets one. |
| `IMAGE_MODEL` | A current OpenAI GPT Image model id. |
| `IMAGE_QUALITY` | `low`, `medium`, `high`, or `auto`. |
| `IMAGE_COUNT` | How many images to request. Use `1` until a full run works. |
| `SEARCH_API_KEY` | The Tavily key for the Strategist. |
| `BLOB_READ_WRITE_TOKEN` | The Vercel Blob token the Designer uses for uploads. |
| `NOTION_TOKEN` | The Notion integration secret. |
| `NOTION_PARENT_PAGE_ID` | The id of the Notion page that campaign pages are created under. |
| `AGENT_TOKEN` | A long random string you invent. The agents send it to each other. |
| `APP_PASSCODE` | The passcode a person types on the first screen. |
| `PUBLIC_URL` | `http://localhost:8000` on your machine. |
| `DATABASE_URL` | The Neon connection string. When it is set, campaigns are stored in Postgres. Leave it empty to keep files in `.data/runs`. |

The app refuses to start when `AGENT_TOKEN` is empty.

From this folder, with the venv active:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://localhost:8000`. Enter the passcode, fill the brief, and press Start. The progress page updates in place. When the Critic accepts the work, the review screen shows the image and the captions. Approve creates the Notion page. The results page then shows trends, captions, the image, the verdict, and a link to Notion when one was created. Past runs lists the brand, the result, and an estimate.

To run the same loop from the command line, pass a JSON brief. `--skip-images` skips the Designer:

```bash
python -m director --skip-images brief.json
```

Each step prints `round agent verdict seconds`. The last line is `outcome rounds seconds`.

Run the tests from this folder, the one that contains `common/` and `tests/`. Do not run them from inside `tests/`.

```bash
env -u OPENAI_API_KEY -u DATABASE_URL python -m pytest -q
```

That command unsets `OPENAI_API_KEY` so the suite uses fakes and does not call OpenAI.

## Passcode

The first screen posts the typed passcode to `POST /api/passcode`. The server compares it with `APP_PASSCODE` using a constant-time compare. A match sets an httpOnly cookie named `passcode`. A mismatch returns 401 and does not set the cookie.

Every `/api/runs` route requires that cookie. `/health`, the website, and the agent cards do not. The passcode is not the agent token. `AGENT_TOKEN` is only for `/a2a` and `/mcp`.

## Verdict

The Critic returns one JSON object:

```json
{
  "verdict": "APPROVED",
  "redo": "none",
  "scores": {"on_brief": 5, "brand_voice": 5, "image_match": 5},
  "feedback": "On brief."
}
```

`verdict` is `APPROVED` or `NEEDS_REVISION`. `redo` is `copy`, `image`, `both`, or `none`. `APPROVED` is allowed only with `redo` set to `none`, and `none` is allowed only with `APPROVED`. Each score is an integer from 1 to 5. `feedback` is at most 299 characters.

On `NEEDS_REVISION`, the loop reruns only what `redo` names. An image redo does not change the captions. A bad verdict is sent back to the Critic once. If it is still invalid, the run ends as `CRITIC_FORMAT_ERROR`.

## Outcome codes

A run ends with exactly one of these:

| Code | When |
| --- | --- |
| `APPROVED` | The Critic approves the captions and the images. |
| `MAX_REVISIONS_REACHED` | Round 5 ends without approval. The highest-scoring version is kept. |
| `AGENT_TIMEOUT` | An agent does not answer. The call is retried after 2 seconds and again after 5 seconds, then the run stops. |
| `AGENT_ERROR` | An agent raises an error. |
| `BAD_REPLY` | An agent returns a reply in the wrong shape. |
| `CRITIC_FORMAT_ERROR` | The Critic's verdict is still invalid after one retry. |
| `IMAGES_MISSING` | The Designer returns no images. The run stays on review. The Project Manager is not called. |
| `NOTION_SYNC_FAILED` | Notion does not accept the page. The timeline is kept. |

When `DATABASE_URL` is set, the campaign is one row in the `runs` table, and the estimate is one row in `campaign_cost`. When that setting is empty, the campaign is `.data/runs/<id>.json`. Either record keeps each step's reply, verdict, seconds, and cost. The cost is an estimate from text-token and image-token rates. Search is not included. Past runs shows the total as dollars and the word estimate, or a dash when nothing was measured.
