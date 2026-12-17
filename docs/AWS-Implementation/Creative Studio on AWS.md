# Creative Studio on AWS

Dec 16, 2026 · @Soumyajit Surai

This is the CLI version of Pattern D. The same build, configured in the AWS console, is in [Creative Studio on AWS (console).md](Creative%20Studio%20on%20AWS%20(console).md).

This is Pattern D from the architecture slide: a distributed team plus a reviewer. The running app is one FastAPI process on Vercel. These steps split that process into the pieces on the slide, and leave the brief, the verdict, the five-round loop, and the Notion page the same.

The slide shows this shape:

- A marketer uses a browser.
- The UI tier is App Runner or Amplify. It holds the campaign brief and the results.
- The Creative Director is its own AgentCore runtime. It is an A2A client. Code parses the Critic's verdict.
- Each specialist is its own AgentCore runtime and an A2A server. Calls use SigV4 or a Cognito JWT.
- Designer calls a Bedrock image model (Stability or Nova Canvas) and stores the PNG in S3. The reply carries a URL.
- Copywriter, Critic, Project Manager, and Brand Strategist call Amazon Bedrock for text.
- Search and Notion sit behind AgentCore Gateway as MCP tools.
- CloudWatch holds traces and metrics for each agent.
- A needs-revision verdict returns to the Director. Specialists do not call each other.

Do this in order. Each step has a check. Do not put secret values in the repo. Use the setting names below and type the values in the AWS console or in Secrets Manager.

## What stays the same

Keep these behaviors. They are already tested in this repo.

| Behavior | Where it lives now |
| --- | --- |
| One brief: brand, product, audience, voice, banned words, launch date, image count 1–3 | `web/app/page.tsx` |
| Passcode cookie on `/api/runs`. Constant-time compare | `common/auth.py` |
| Director is the only caller. Order is code | `director/loop.py` |
| Round cap is 5. Best version is kept. The Project Manager runs only after a person approves a Critic verdict of `APPROVED` | `director/loop.py` `ROUND_CAP` |
| Verdict is `APPROVED` only with redo `none`. Scores are 1–5. Feedback is under 300 characters | `common/contract.py` |
| Strategist returns 3–5 insights that each have text and a URL, or `SEARCH_UNAVAILABLE` | `agents/strategist/graph.py` |
| Copywriter returns exactly 3 captions. Skill file sets length and hashtags | `agents/copywriter/` |
| Designer prompt bans real faces, other brands' logos, and text. One safer retry, then an empty list | `agents/designer/graph.py` |
| Image object name is `campaigns/<run_id>/<round>-<n>.png`. Reply is `{url, prompt}` | `agents/designer/graph.py` |
| Timeline works back from the launch date. Title is brand or product, then local time | `agents/pm/graph.py` |
| Notion page starts with "Needs review", then Brief, Captions, Image, Timeline, and the run id. Reuse a page only when the body contains this run id | `notion/server.py` |
| Outcomes: `APPROVED`, `MAX_REVISIONS_REACHED`, `IMAGES_MISSING`, `NOTION_SYNC_FAILED`, `CRITIC_FORMAT_ERROR`, `AGENT_TIMEOUT`, `AGENT_ERROR`, `BAD_REPLY` | `director/loop.py` |
| Each specialist call may take 300 seconds | `director/client.py` |

The website screens stay the screens in `docs/UI-UX/Creative Studio wireframes.md`: passcode, new campaign, progress, review, results, and past runs. Progress has a Cancel button. It posts to `POST /api/runs/{id}/cancel`. The step already running finishes, then Results says cancelled.

## Where each piece goes

| Running app | AWS |
| --- | --- |
| `web/out` plus `app/main.py` passcode and run routes | App Runner service. The browser talks only to this service. |
| `director/loop.py` and `director/client.py` | Creative Director AgentCore runtime. A2A client only. |
| `agents/strategist` | Brand Strategist runtime. Bedrock for any text. Search through Gateway. |
| `agents/copywriter` | Copywriter runtime. Bedrock text model. |
| `agents/critic` | Critic runtime. Bedrock text model. |
| `agents/designer` | Designer runtime. Bedrock image model. S3 for the PNG. |
| `agents/pm` and `notion/server.py` | Project Manager runtime. Notion through Gateway. |
| `config/agents.yaml` localhost URLs | The five runtime URLs, written at deploy time. |
| `AGENT_TOKEN` bearer header | SigV4 from the Director's runtime role. The UI does not hold an agent credential. |
| `OPENAI_API_KEY`, `TEXT_MODEL`, `IMAGE_MODEL` | Bedrock model ids in `TEXT_MODEL` and `IMAGE_MODEL`. No OpenAI key. |
| `BLOB_READ_WRITE_TOKEN` | S3 bucket. The Designer runtime role can `s3:PutObject`. |
| `SEARCH_API_KEY` | Secret used only by the Gateway search target. |
| `NOTION_TOKEN`, `NOTION_PARENT_PAGE_ID` | Secrets used only by the Gateway Notion target. |
| `.data/runs/` or `/tmp/creative-studio-runs` | S3 object `runs/<run_id>.json`. The Director reads and writes it. |
| Vercel `maxDuration` 300 | Runtime timeout of at least 300 seconds on the Director and each specialist. |

Amplify Hosting can serve the Next.js site, but the run API is Python. Use App Runner for the UI so the passcode, the static site, and the run routes stay in `app/main.py`. Do not mount the five agents or `/mcp` on that service.

## 1. Account, region, and tools

Use one AWS account and one region for every resource in this document. `us-east-1` is a safe default because Bedrock image models are not in every region. Pick the region before you create the bucket.

On your machine:

```bash
aws sts get-caller-identity
aws configure get region
```

The account id and the region from those two commands are the account and region for the rest of the steps.

Install or update the AgentCore CLI. This build needs version 0.9.0 or later:

```bash
agentcore --version
```

If the version is older, run `agentcore update`.

Python for local packaging is 3.12 from Homebrew or python.org. Do not use Anaconda, Miniconda, or conda.

```bash
/opt/homebrew/bin/python3.12 -m venv .venv
```

Check: `aws sts get-caller-identity` prints an account id, and `agentcore --version` is 0.9.0 or later.

## 2. Turn on the Bedrock models

In the Bedrock console, in the same region, enable model access for:

- One text model. This replaces `gpt-4o-mini`. Put its model id in `TEXT_MODEL`. A Nova text model or Claude Haiku is enough for captions and the verdict. The Copywriter, Critic, Strategist, and Project Manager all use this id.
- One image model. The slide names Stability or Nova Canvas. Put its model id in `IMAGE_MODEL`. Nova Canvas is `amazon.nova-canvas-v1:0` where that model is available. If you enable a Stability model instead, `IMAGE_MODEL` is that model's id.

Confirm both ids appear:

```bash
aws bedrock list-foundation-models --region "$(aws configure get region)" \
  --query 'modelSummaries[?modelLifecycle.status==`ACTIVE`].modelId' \
  --output text
```

Check: both chosen ids are in that list. Do not call a model that is not in the list. Cross-region inference profile ids start with `us.`, `eu.`, `apac.`, or `global.`. If you use one, model access must be on in every region that profile can route to.

## 3. Private bucket for images and run files

Create one private bucket. Block all public access. Versioning can stay off.

```bash
aws s3api create-bucket --bucket creative-studio-runs-<account-id> --region "$(aws configure get region)"
aws s3api put-public-access-block --bucket creative-studio-runs-<account-id> \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
```

Use your account id in the bucket name. Put the name in `RUN_BUCKET`.

Object keys, matching the app today:

- Image: `campaigns/<run_id>/<round>-<n>.png`
- Run file: `runs/<run_id>.json`

A presigned URL signed by a runtime role dies when that role's session dies, which is hours, not days. The Notion page has to stay open for a reviewer after the run. Do not store a short-lived presigned URL in the page.

Add a CloudFront distribution in front of the bucket with origin access control. The bucket policy allows `s3:GetObject` only from that distribution. The Designer stores this URL in the reply:

`https://<distribution-domain>/campaigns/<run_id>/<round>-<n>.png`

That is the `url` field the website and the Notion page already expect. The object itself stays private.

Check: a browser open of the CloudFront URL returns 403 before any image is uploaded. After a test upload from the CLI, the same URL returns the PNG and the raw S3 URL still returns 403.

## 4. Secrets

Create one secret in Secrets Manager, JSON, name `creative-studio/app`. Keys:

| Key | Who reads it | Replaces |
| --- | --- | --- |
| `APP_PASSCODE` | UI service | The passcode on the first screen |
| `SEARCH_API_KEY` | Gateway search target only | Tavily key in the Strategist |
| `NOTION_TOKEN` | Gateway Notion target only | Notion integration secret |
| `NOTION_PARENT_PAGE_ID` | Gateway Notion target only | Parent page for campaign pages |
| `TEXT_MODEL` | Copywriter, Critic, and any text call | `gpt-4o-mini` |
| `IMAGE_MODEL` | Designer | OpenAI image model id |
| `IMAGE_QUALITY` | Designer | `low`, `medium`, `high`, or `auto`, if the Bedrock model uses it |
| `IMAGE_COUNT` | Designer | `1` until a full run works |

There is no `OPENAI_API_KEY` and no `BLOB_READ_WRITE_TOKEN`. There is no `AGENT_TOKEN` once SigV4 is in place. `PUBLIC_URL` becomes the App Runner URL of the UI, not localhost.

Check: `aws secretsmanager get-secret-value --secret-id creative-studio/app` returns the JSON. The values stay in the console. They are not written into git.

## 5. Identity for agent calls

The slide allows SigV4 or a Cognito JWT on the specialist runtimes. Use SigV4.

Create these roles. Each role trusts `bedrock-agentcore.amazonaws.com`.

| Role | May do |
| --- | --- |
| `creative-studio-ui` | Read `APP_PASSCODE` from the secret. Read and write `runs/*` in the bucket. Invoke only the Director runtime. No Bedrock, no Notion, no Tavily. |
| `creative-studio-director` | Read and write `runs/*`. Invoke the five specialist runtimes. No Bedrock, no S3 image write, no Notion, no Tavily. |
| `creative-studio-strategist` | `bedrock:InvokeModel` on `TEXT_MODEL` only if the graph calls a model. Invoke the Gateway search target. Nothing else. |
| `creative-studio-copywriter` | `bedrock:InvokeModel` on `TEXT_MODEL`. |
| `creative-studio-critic` | `bedrock:InvokeModel` on `TEXT_MODEL`. |
| `creative-studio-designer` | `bedrock:InvokeModel` on `IMAGE_MODEL`. `s3:PutObject` on `campaigns/*`. |
| `creative-studio-pm` | Invoke the Gateway Notion target. |
| `creative-studio-gateway` | Read `SEARCH_API_KEY`, `NOTION_TOKEN`, and `NOTION_PARENT_PAGE_ID`. Call `https://api.tavily.com` and `https://api.notion.com`. |

The UI role cannot call a specialist. A specialist role cannot call another specialist. That keeps the slide's rule: the Director is the only A2A client.

Check: in IAM, each role's trust policy names AgentCore or App Runner, and the permission policy does not contain `*` on `Action` and `Resource` together.

## 6. Gateway for search and Notion

AgentCore Gateway is the only path out to Tavily and Notion. The specialist code stops calling those hosts itself.

Two Gateway targets:

1. Search. Upstream is `POST https://api.tavily.com/search` with `max_results` 5 and a 30 second timeout. The Gateway adds `Authorization: Bearer <SEARCH_API_KEY>`. The Strategist sends the same query it builds today from brand, product, and audience.
2. Notion. Move the tool in `notion/server.py` behind the Gateway. Keep the tool name `create_campaign_page`. Keep Notion API version `2022-06-28` and the 30 second timeout. The page body still starts with "Needs review", then Brief, Captions, Image, Timeline, and the run id. A second call still reuses a page only when the body contains this run id.

The Project Manager calls the Gateway at the URL you will put in `MCP_URL`. It does not call `{public base}/mcp/` anymore. Remove the `/mcp` mount from the UI service so the Notion token is not on the box the browser can reach.

Check: from a test role that may invoke the Gateway, a search for a known brand returns results that include a URL, and a test page appears under `NOTION_PARENT_PAGE_ID`. From the laptop, `curl` of the Gateway URL without SigV4 returns 403.

## 7. Six runtimes

Package six AgentCore projects. Each one is deployed on its own. Do not deploy them as one service.

| Runtime | Code it starts from | Listens as |
| --- | --- | --- |
| `creative-studio-director` | `director/loop.py`, `director/client.py`, `common/contract.py` | One HTTP entry the UI calls: advance this run by one specialist |
| `creative-studio-strategist` | `agents/strategist/graph.py` | A2A server. `POST /` runs `strategist_post` |
| `creative-studio-copywriter` | `agents/copywriter/graph.py` and `agents/copywriter/skills/instagram-copywriting/SKILL.md` | A2A server. `POST /` runs `copywriter_post` |
| `creative-studio-critic` | `agents/critic/graph.py`, `common/contract.py` | A2A server. `POST /` runs `critic_post` |
| `creative-studio-designer` | `agents/designer/graph.py` | A2A server. `POST /` runs `designer_post` |
| `creative-studio-pm` | `agents/pm/graph.py` | A2A server. `POST /` runs `pm_post` |

The request and reply JSON stay the shapes in `director/loop.py` `_payload`. Do not add fields the website does not already store.

For each specialist project:

```bash
agentcore validate
agentcore deploy --dry-run
```

Read the dry run. Then:

```bash
agentcore deploy -y
```

Set the runtime timeout to at least 300 seconds. The client in `director/client.py` already waits 300 seconds and then retries after 2 seconds and after 5 seconds.

Write the five specialist URLs into `config/agents.yaml` for the Director project only. The UI does not get a copy of that file.

Agent cards can stay readable. `POST /` on a specialist must require SigV4. The Director signs with its runtime role. Delete the `Authorization: Bearer <AGENT_TOKEN>` header from `director/client.py` when the signer is in place.

Check: `agentcore status` shows all six runtimes healthy. A signed `GET` of each specialist's agent card returns the card. An unsigned `POST /` returns 401 or 403.

## 8. Change the specialist code

Do these edits in the specialist projects. Leave the reply shapes alone.

**Copywriter and Critic.** Replace `ChatOpenAI` with `ChatBedrockConverse` from `langchain-aws`. The model id is `TEXT_MODEL` from the secret. The skill file still travels with the Copywriter. Banned words still come from the brief, not from the skill file. Round 1 still sends empty feedback. A redo still includes the Critic's feedback and changes only that.

**Strategist.** Delete the direct `httpx` call to `https://api.tavily.com`. Call the Gateway search target with SigV4. Keep the rest of `agents/strategist/graph.py`: drop a result that has no URL, keep at most 5, and if fewer than 3 survive, return `SEARCH_UNAVAILABLE` with empty lists. The Copywriter still runs after that. Tone is still the brief's voice.

**Designer.** Replace `OpenAI().images.generate` and `blob.put_blob`.

1. Build the prompt with `image_prompt`. The bans stay: no real faces, no other brands' logos, no text in the picture.
2. Invoke `IMAGE_MODEL` on Bedrock. Ask for `IMAGE_COUNT` PNGs.
3. On failure, invoke once more with the same prompt plus the string in `SAFER`.
4. Put each PNG at `campaigns/<run_id>/<round>-<n>.png` with `Content-Type: image/png`. Overwrite the same key on a retry.
5. Return `{url, prompt}` where `url` is the CloudFront URL from step 3. Return no image bytes.
6. If the second attempt fails, return `{images: [], error: "image generation failed"}`. The loop sets `IMAGES_MISSING` and stays on review. The Project Manager is not called.

`IMAGE_COUNT` comes from the secret, not from the number stored on the brief. That matches the running app. The form stores 1.

**Project Manager.** `mcp_url()` returns `MCP_URL` (the Gateway), not `{public base}/mcp/`. The timeline math in `timeline_from` stays. The title stays `Brand — YYYY-MM-DD HH:MM`. If Notion fails, still return the timeline and `notion_error`. The loop still sets `NOTION_SYNC_FAILED`.

Check: the existing pytest suite, with fakes, still passes. Do not point the tests at live Bedrock.

```bash
env -u OPENAI_API_KEY python -m pytest -q
```

## 9. Change the Director

The UI no longer imports `director.loop` inside the request. `POST /api/runs/{id}/next` on App Runner does one thing: call the Director runtime with the run id, then return the work JSON the Director saved.

The Director runtime, for one call:

1. Load `runs/<run_id>.json` from S3. If it is missing, return 404.
2. If `run_status` is `cancelled`, do not call a specialist.
3. Run `advance` once. That calls exactly one specialist, using `config/agents.yaml` and SigV4.
4. Parse the Critic with `Verdict` in `common/contract.py`. An invalid verdict is retried once, then the run ends `CRITIC_FORMAT_ERROR` and does not spend a round. An approval that also asks for a rewrite is rejected immediately.
5. Save the work back to the same S3 key.
6. Return the work JSON.

`python -m director` can stay as a local client that calls the same Director runtime, including `--skip-images`.

The retry pauses stay 2 seconds then 5 seconds. Do not add a sleep in the unit test that covers timeout.

Check: a fake specialist that returns `NEEDS_REVISION` / `copy` causes a second Copywriter call on the next advance, and a fake that never approves stops at round 5 without calling the Designer. Those tests already exist in `tests/test_director_loop.py`.

## 10. UI on App Runner

Build the site the way the repo already does:

```bash
cd web
npm install
npm run build
cd ..
```

`web/out` must exist in the image. It is gitignored.

The container runs:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Before the image is built, remove the agent mounts and the `/mcp` mount from `app/main.py`. Leave `/health`, `/api/passcode`, `/api/runs`, and the static files.

`app/runs.py` stops writing a local file. `_load` and `_save` call the Director runtime, which owns `runs/<run_id>.json`. Create still starts a new work object. The first save can be a direct `PutObject` from the UI role, or the first Director call. Either way the next App Runner instance must read the same object. That is the fix for the Vercel behavior where a new instance cannot see `/tmp`.

Passcode behavior does not change. `APP_PASSCODE` comes from the secret. The cookie is still httpOnly and SameSite=lax. `/api/runs` still returns 401 without it.

Set the App Runner service health check to `GET /health`. Set the request timeout above 300 seconds, because one `/next` waits on one specialist.

Put the service URL in `PUBLIC_URL`.

Check: `GET https://<service>/health` returns `{"status": "ok"}` with no cookie. `POST /api/runs` without the cookie returns 401. The passcode screen loads.

## 11. Logs and metrics

Turn on tracing for all six runtimes and for the Gateway. Each runtime writes to its own CloudWatch log group.

Log, on every specialist call, the run id, the agent name, the round, the latency, and the outcome when the run has one. Do not log the brief, the captions, the Notion token, the search key, or the passcode.

Add a metric for the outcome code when a run reaches a terminal outcome. Low cardinality only: the outcome string, not the run id.

Check: after a test call, the Director log group contains the run id and the specialist name, and a search of that log group for `NOTION_TOKEN` or `SEARCH_API_KEY` finds nothing.

## 12. Deploy order

Deploy from the inside out so each check has somewhere to land.

1. Bucket, CloudFront, secret, and roles (steps 3–5).
2. Gateway targets (step 6). Prove search and a Notion page.
3. Five specialist runtimes (steps 7–8). Prove each card and one signed `POST /` with a saved brief fixture.
4. Director runtime (step 9). Prove one advance against the Strategist.
5. App Runner UI (step 10). Prove the passcode and one `/next`.
6. One full campaign with `IMAGE_COUNT=1`.

A full campaign uses the same path as the live Vercel runs: Harbor Coffee or a new brief. You should see a CloudFront image, three captions, a verdict, and a Notion page whose body contains the run id.

## 13. Prove the guardrails

Run these after the first full campaign. Use a brief you can throw away.

| Check | What you do | What you should see |
| --- | --- | --- |
| Passcode | Wrong code, then the real code | The card stays, then the brief opens |
| Browser cannot see agents | Unsigned `POST` to a specialist URL | 401 or 403 |
| Search failure | Break the Gateway search target, start a run | `SEARCH_UNAVAILABLE`, then captions from the brief, no invented sources |
| Bad verdict | Point the Critic at a stub that returns `{verdict: APPROVED, redo: copy}` | `CRITIC_FORMAT_ERROR`. Round is not spent. No Notion page |
| Five caption rejections | Stub that always returns `NEEDS_REVISION` / `copy` | `MAX_REVISIONS_REACHED`, best captions kept, Designer has no log line |
| Image failure | Deny `bedrock:InvokeModel` on the Designer role | Captions kept, `IMAGES_MISSING`, Notion page still created |
| Notion failure | Wrong `NOTION_PARENT_PAGE_ID` | Timeline present, `NOTION_SYNC_FAILED` |
| New UI instance | Run two `/next` calls far enough apart that App Runner starts a second instance | The second call loads the same run from S3. It does not 404 |
| Secrets | CloudWatch Logs Insights on all six groups | No hit for the Notion token or the search key |
| Tests | `env -u OPENAI_API_KEY python -m pytest -q` | The suite passes on fakes |

## Settings the running app uses, and their AWS home

| Setting | AWS home |
| --- | --- |
| `TEXT_MODEL` | Secret. Bedrock text model id |
| `IMAGE_MODEL` | Secret. Bedrock image model id |
| `IMAGE_QUALITY` | Secret, if the image model accepts it |
| `IMAGE_COUNT` | Secret. Designer reads this, not the form value |
| `SEARCH_API_KEY` | Secret. Gateway only |
| `NOTION_TOKEN` | Secret. Gateway only |
| `NOTION_PARENT_PAGE_ID` | Secret. Gateway only |
| `APP_PASSCODE` | Secret. UI only |
| `PUBLIC_URL` | App Runner service URL |
| `RUN_BUCKET` | Bucket name from step 3 |
| `MCP_URL` | Gateway URL |
| `OPENAI_API_KEY` | Remove |
| `BLOB_READ_WRITE_TOKEN` | Remove |
| `AGENT_TOKEN` | Remove after SigV4 works |

## What this does not decide

- The current app already stores an estimate from text-token and image-token rates, in the campaign document and in `campaign_cost`. This plan does not add another cost source. Search stays out of the estimate.
- Five caption rejections still skip the Designer. That is the loop, not the host.
- `image_match` is still unmeasured against a person's judgment.
- The form's image count still does not drive generation until you change the Designer to read the brief instead of `IMAGE_COUNT`.
- Posting to Instagram, accounts, and a mobile app stay out of scope, the same as the current release.

## Related documents

- [Creative Studio on AWS (console).md](Creative%20Studio%20on%20AWS%20(console).md)
- [Creative Studio AWS high-level design.md](Creative%20Studio%20AWS%20high-level%20design.md)
- `docs/Architecture/Creative Studio high-level design (HLD).md`
- `docs/PRD/Creative Studio product requirements (PRD).md`
- `docs/BRD/Creative Studio business requirements (BRD).md`
- `docs/UI-UX/Creative Studio wireframes.md`
- `docs/Testing/Creative Studio testing.md`
- `README.md`
