# Creative Studio: AWS high-level design

Dec 16, 2026 · @Soumyajit Surai

This is the AWS shape of the same product described in `docs/Architecture/Creative Studio high-level design (HLD).md`. The brief, the verdict, the five-round loop, the screens, and the Notion page do not change. What changes is where each part runs, and which service replaces OpenAI, Tavily-from-the-process, Vercel Blob, and the shared bearer token.

The running app is one FastAPI process. This design splits that process the way Pattern D does: a UI tier, a Creative Director runtime, and one runtime per specialist.

How to build it is in [Creative Studio on AWS.md](Creative%20Studio%20on%20AWS.md) and [Creative Studio on AWS (console).md](Creative%20Studio%20on%20AWS%20(console).md). Use one of those, not both, on a given account.

## Purpose and scope

**Purpose.** Turn one campaign brief into captions, images, and a launch timeline a person can review on a Notion page.

**In this build:** one brief per run; sourced trends; exactly three captions; images after the captions pass; a Critic whose verdict the code reads; a revision loop; a timeline written to Notion; a passcode-gated website; the same loop from the command line.

**Left out:** posting to social networks, user accounts, saved brand kits, video, carousels, languages other than English, and image editing.

**Design goals:**

1. The Critic's verdict is machine-readable. Code decides the next step.
2. Each specialist still has one request and reply shape, so a test can replace it with a fake.
3. A failure ends as one named outcome. An invalid verdict is never treated as approval.
4. Secrets live in Secrets Manager. They are not written into the repo, into container environment as raw tokens, or into CloudWatch.
5. A demo run stays small: one image unless `IMAGE_COUNT` says otherwise.
6. A run file survives a new UI instance. The Vercel design stores that file on instance disk. This design stores it in S3.

## System overview

```mermaid
flowchart LR
  person[Person]
  ui[App Runner UI]
  director[Director runtime]
  agents[Five specialist runtimes]
  gw[AgentCore Gateway]
  bedrock[Amazon Bedrock]
  s3[S3 and CloudFront]
  notion[Notion]

  person -->|passcode cookie| ui
  ui -->|one step| director
  director -->|SigV4 A2A| agents
  agents -->|text and images| bedrock
  agents -->|search and Notion| gw
  agents -->|PNG| s3
  gw --> notion
  director -->|run JSON| s3
```

The browser talks only to the App Runner service. That service serves the static site and the run API. It does not mount the five agents or the Notion tool.

A run is still too long for one request. The site calls `POST /api/runs/{id}/next` for the next step. Each of those calls does one specialist. The UI forwards the run id to the Director runtime. The Director loads the run from S3, calls one specialist, and writes the run back.

The Director is the only A2A client. Specialists do not call each other. A needs-revision verdict returns to the Director, and the Director chooses the next specialist in code.

## Integrations

| Boundary | What crosses it | Credential |
| --- | --- | --- |
| Browser to UI | Passcode cookie, then the run routes | `APP_PASSCODE` on the UI role only |
| UI to Director | Run id in, work JSON out | UI role may invoke only the Director runtime |
| Director to a specialist | One JSON request, one JSON reply, SigV4 | Director role may invoke only the five specialist runtimes |
| Copywriter, Critic, and any text call to Bedrock | Prompt in, text out | That runtime's role, `TEXT_MODEL` only |
| Designer to Bedrock | Image prompt in, PNG bytes out | Designer role, `IMAGE_MODEL` only |
| Designer to S3 | PNG at `campaigns/<run_id>/<round>-<n>.png` | Designer role, `s3:PutObject` on that prefix |
| Reader to the image | CloudFront URL | Bucket stays private. CloudFront origin access control is the only reader |
| Strategist to Gateway | Search query | Strategist role may invoke only the Gateway |
| Project Manager to Gateway | `create_campaign_page` | Project Manager role may invoke only the Gateway |
| Gateway to Tavily and Notion | Search API and Notion API | Gateway role holds `SEARCH_API_KEY` and `NOTION_TOKEN` |
| Director and UI to S3 | `runs/<run_id>.json` | Those two roles, `runs/*` only |

OpenAI, Vercel Blob, and `AGENT_TOKEN` are not part of this design. Tavily and Notion stay, but only the Gateway calls them.

## Components

| Component | Responsibility | How it runs | What it calls |
| --- | --- | --- | --- |
| Website | Passcode, brief, progress, results, past runs | Next.js static export in `web/out`, served by FastAPI on App Runner | `POST /api/passcode` and `/api/runs` on the same service |
| Director | Order of work, verdict check, revision cap, run record | AgentCore runtime. `director/loop.py`. One step per call. `python -m director` calls the same runtime | A2A, signed with the Director role, to the five specialist URLs in `config/agents.yaml` |
| Brand Strategist | 3 to 5 sourced insights and a tone | AgentCore runtime. LangGraph | Gateway search target. Bedrock only if the graph itself calls a text model |
| Copywriter | Exactly three captions. Style rules live in a skill file | AgentCore runtime. LangGraph | Bedrock `ChatBedrockConverse` with `TEXT_MODEL` |
| Designer | Image prompt, images, stable links | AgentCore runtime. LangGraph | Bedrock image model (`IMAGE_MODEL`, `IMAGE_QUALITY`, `IMAGE_COUNT`) and S3 |
| Critic | Scores the work and returns the verdict | AgentCore runtime. LangGraph | Bedrock with `TEXT_MODEL` |
| Project Manager | Timeline from the launch date, then the Notion page | AgentCore runtime. LangGraph | Gateway Notion target |
| Gateway | Search and `create_campaign_page` | AgentCore Gateway. Inbound auth is IAM | Tavily `https://api.tavily.com` and the Notion API |

`TEXT_MODEL` is a Bedrock text model id, not `gpt-4o-mini`. The image model is Nova Canvas or a Stability model on Bedrock, which is what the Pattern D slide names. The Copywriter skill file is still `agents/copywriter/skills/instagram-copywriting/SKILL.md`. Banned words still live on the brief, not in that file.

The UI role cannot call a specialist. A specialist role cannot call another specialist.

## Main flow

The order is the same as the high-level design.

1. Strategist. On success the run keeps the insights and tone. On failure the reply is `SEARCH_UNAVAILABLE` with empty lists, and the Copywriter continues from the brief.
2. Copy lane. Copywriter, then Critic. `redo` of `copy` runs the Copywriter again.
3. When the Critic approves the captions, the lane switches to image. The Designer runs, then the Critic reviews the images. `--skip-images` never calls the Designer.
4. `redo` of `image` reruns the Designer and leaves the captions as they are. `redo` of `both` reruns the Copywriter and the Designer.
5. Project Manager. It builds the timeline, then creates the Notion page through the Gateway. The run is finished.

The cap stays 5 rounds (`ROUND_CAP` in `director/loop.py`). At the cap the loop keeps the highest-scoring version and sets `MAX_REVISIONS_REACHED`. An unparsed Critic reply does not spend a round: the Critic is asked once more, then the run ends as `CRITIC_FORMAT_ERROR`.

Images are requested only after the Critic has approved the captions, or when a later verdict asks for an image redo.

Each specialist runtime timeout is at least 300 seconds, matching the client timeout in `director/client.py`.

## Interfaces and contracts

**Transport.** Each specialist is an A2A server on its own runtime. The card can stay open. A POST requires SigV4 from the Director role. Addresses live in `config/agents.yaml` on the Director only. The body is one JSON object. The reply is one JSON object. The request and reply fields are the table below, unchanged from the high-level design.

**Passcode.** `POST /api/passcode` compares the body with `APP_PASSCODE` using a constant-time compare. A match sets an httpOnly cookie named `passcode`. Every `/api/runs` route returns 401 without that cookie. `/health` stays open. The passcode is not an agent credential. There is no `AGENT_TOKEN` in this design.

**Runs.** `POST /api/runs` creates a run and stores it. `POST /api/runs/{id}/next` asks the Director to perform one specialist call. `POST /api/runs/{id}/cancel` marks it cancelled. `GET /health` returns `{"status": "ok"}`.

| Agent | Request | Reply |
| --- | --- | --- |
| Strategist | `run_id`, `brief` | `insights` (up to 5, each with text and a URL), `tone`, `sources`. On failure: `status` `SEARCH_UNAVAILABLE` and empty lists |
| Copywriter | `run_id`, `round`, `brief`, `insights`, `tone`, `feedback` (empty on round 1) | `captions`, exactly 3 strings. A hashtag-only line is folded onto the caption above it. One retry if the count is still wrong |
| Designer | `run_id`, `round`, `brief`, `captions`, `feedback` | `images`: `{url, prompt}`. No image bytes. On failure: an empty list and `error` |
| Critic | `run_id`, `round`, `brief`, `captions`, `images` | The verdict object |
| Project Manager | `run_id`, `brief`, `captions`, `images`, `launch_date`, `created_at` | `timeline` (task, owner, due), `notion_page_url` or `notion_error` |

**Verdict.** Unchanged. One JSON object, including a JSON fence. `verdict` is `APPROVED` or `NEEDS_REVISION`. `redo` is exactly `copy`, `image`, `both`, or `none`. `APPROVED` pairs with `none`. Scores are whole numbers from 1 to 5. A score of exactly 0 is stored as 1. `feedback` is one sentence under 300 characters. A second bad reply ends the run as `CRITIC_FORMAT_ERROR`. An approval that also asks for a rewrite is rejected immediately.

**Notion tool.** `create_campaign_page(title, brief, captions, image_urls, timeline, run_id)` returns `{page_url}` or `{error}`. The page is a child of `NOTION_PARENT_PAGE_ID`. The body is Needs review, then Brief, Captions, Image, and Timeline. Timeline items are earliest first: Prepare the images, Review the captions, Schedule the posts, Publish the campaign. The title is the brand, or the product, then the local time. A second call reuses a page only when that page's body contains this `run_id`. The tool runs behind the Gateway, not on the UI.

**Image URL.** `url` is `https://<cloudfront-domain>/campaigns/<run_id>/<round>-<n>.png`. A presigned URL from a runtime role expires with that role's session, so it is not what the Notion page stores.

## Data and storage

| Data | Where | Who writes it |
| --- | --- | --- |
| Run report | `s3://<RUN_BUCKET>/runs/<run_id>.json` | Director. The UI may create the first object. Both roles can read it |
| Images | Private S3, `campaigns/<run_id>/<round>-<n>.png`. CloudFront is the public URL | Designer. A retry overwrites the same key |
| Campaign page | Notion, under the parent page | Project Manager through the Gateway |
| Secrets | Secrets Manager secret `creative-studio/app` | A person, in the console or the CLI. The app reads the names and does not print the values |

The run report keeps the brief, each step's reply, verdict, seconds, and cost. The current app fills that cost from text-token and image-token rates and also writes `campaign_cost`. Search is not included.

The bucket blocks public access. CloudFront origin access control is the only principal allowed `s3:GetObject` for readers. The Designer role can `s3:PutObject` on `campaigns/*`. The UI and Director roles can read and write `runs/*` only.

A new App Runner instance loads the same run object. That replaces the Vercel behavior where a new function instance cannot see `/tmp`.

## Security

- Specialist `POST` requires SigV4. The Director role is the only caller.
- The Gateway requires SigV4. The Strategist and Project Manager roles are the only callers, each for its own tool.
- `/api/runs` requires the passcode cookie.
- `/health` is open. Agent cards may stay open. A card does not accept a specialist call.
- The UI does not hold the Tavily key, the Notion token, or a specialist credential.
- Search results are findings. The Director's order is code, so a web page cannot choose the next agent.
- The Notion page is created as Needs review. The app does not post to a social network.
- The image prompt bans real faces, other brands' logos, and text in the picture. One safer retry, then an empty image list.
- Logs carry the run id, agent name, round, latency, and outcome. They do not carry the brief, the captions, or a secret.

## Reliability

| Failure | What the code does | Outcome |
| --- | --- | --- |
| Specialist times out | Retry after 2 seconds, then after 5 seconds | `AGENT_TIMEOUT` |
| Specialist raises | Stop | `AGENT_ERROR` |
| Reply has the wrong shape | Stop | `BAD_REPLY` |
| Critic verdict still invalid after one retry | Stop. The round is not spent | `CRITIC_FORMAT_ERROR` |
| Round 5 ends without approval | Keep the highest-scoring version, then ask the Project Manager | `MAX_REVISIONS_REACHED` |
| Designer returns no images | Keep the captions and ask the Project Manager | `IMAGES_MISSING` |
| Notion write fails | Keep the timeline | `NOTION_SYNC_FAILED` |
| Search fails | Empty insights. Copywriter still runs | Run continues. The strategist reply is `SEARCH_UNAVAILABLE` |
| Person cancels | `run_status` becomes `cancelled`. Later `/next` calls do not advance it | No new outcome |
| UI instance is replaced | The next `/next` reads `runs/<run_id>.json` from S3 | The run continues |

`APPROVED` is set only when the Critic approves and the image lane is done, or images were skipped.

## Guardrails

The checks in the high-level design still hold. These are the ones this design moves.

### Person

- The passcode compare and the httpOnly cookie stay on the UI.
- Cancel still stops later steps.
- The page still opens as Needs review.

### Website

- The browser talks only to App Runner. Bedrock, S3 writes, Tavily, and Notion are not reachable from that service.
- The progress screen still shows the brief as read-only fields.

### Director

- The order of agents is code.
- Calls are SigV4, not a shared bearer token.
- The verdict rules, the 5-round cap, the image lane, and the timeout retries are unchanged.

### Brand Strategist

- Still returns at most 5 insights with text and a URL, or `SEARCH_UNAVAILABLE`.
- The search call goes to the Gateway. The Strategist process does not see `SEARCH_API_KEY`.

### Copywriter and Critic

- The caption rules and the verdict contract are unchanged.
- The model is Bedrock `TEXT_MODEL`.

### Designer

- The prompt bans and the single safer retry are unchanged.
- Bytes go to a private object. The reply holds the CloudFront URL.

### Project Manager and Gateway

- The timeline and the reuse rule are unchanged.
- `/mcp` is not mounted on the UI. The Gateway holds the Notion token.

## Website

The site is the same static Next.js export. App Runner's FastAPI serves `web/out`. Screens, colors, and the wordmark are the ones in `docs/UI-UX/Creative Studio wireframes.md` and `docs/interface.md`. Progress has a Cancel button. It posts to `POST /api/runs/{id}/cancel`. The step already running finishes, then Results says cancelled.

## Deployment

One region, `us-east-1`, for the bucket, the models, the runtimes, the Gateway, and App Runner.

| Piece | Service |
| --- | --- |
| UI | App Runner, port 8000, health check `GET /health`, request timeout above 300 seconds |
| Director and five specialists | Six AgentCore runtimes. Inbound auth is IAM |
| Search and Notion | One AgentCore Gateway, two targets |
| Models | Amazon Bedrock |
| Objects | One private S3 bucket and one CloudFront distribution |
| Secrets | One Secrets Manager secret, `creative-studio/app` |
| Logs | One CloudWatch log group per runtime |

`PUBLIC_URL` is the App Runner domain. A laptop can still run the UI against local fakes. The cloud path does not use `http://localhost:8000` as the agent address.

## Decisions

| Topic | High-level design | This design |
| --- | --- | --- |
| Host | One FastAPI app, local and on Vercel | App Runner for the site and run API. AgentCore for the Director and each specialist |
| Who calls whom | Director calls specialists on the same app | Director calls specialists on other runtimes. SigV4 |
| Long runs | One specialist per `/next` | Same. The UI forwards that step to the Director |
| Text model | `gpt-4o-mini` through OpenAI | Bedrock model id in `TEXT_MODEL` |
| Images | OpenAI image API, then a public Blob URL | Bedrock image model, private S3, CloudFront URL |
| Search | Tavily from the Strategist process | Tavily through the Gateway |
| Notion | MCP tool mounted at `/mcp` | Same tool, behind the Gateway |
| Site auth | One shared passcode, httpOnly cookie | Same |
| Agent auth | `AGENT_TOKEN` bearer | IAM SigV4. No shared agent token |
| Run file | Disk on that instance | S3 `runs/<run_id>.json` |
| Rounds | 5 | 5 |
| Message format | One JSON object per request and reply | Same |

## Still open

**Bedrock usage is not copied into the estimate.** The current app fills the cost from text-token and image-token rates. This design does not yet replace that with Bedrock usage.

**Five revisions can skip the image.** If the Critic rejects the captions on all five rounds, the Designer does not run.

**The Designer reads `IMAGE_COUNT`.** The form stores 1 and does not offer another count.

**The image score is unmeasured.** `image_match` is stored. This design does not add a check that the score matches a person's judgment.

The Vercel limit, where a new instance cannot see the run file, is closed here by the S3 object.

## Related documents

- `docs/Architecture/Creative Studio high-level design (HLD).md`
- [Creative Studio on AWS.md](Creative%20Studio%20on%20AWS.md)
- [Creative Studio on AWS (console).md](Creative%20Studio%20on%20AWS%20(console).md)
- [Creative Studio AWS practice prompts.md](Creative%20Studio%20AWS%20practice%20prompts.md)
- `docs/PRD/Creative Studio product requirements (PRD).md`
- `docs/UI-UX/Creative Studio wireframes.md`
