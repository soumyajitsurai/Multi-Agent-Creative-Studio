# Creative Studio on AWS (console)

Dec 16, 2026 · @Soumyajit Surai

This is the console version of Pattern D. The same build, done with the AWS CLI and the AgentCore CLI, is in [Creative Studio on AWS.md](Creative%20Studio%20on%20AWS.md). Use one version for a given account. Do not mix them on the same resources.

The running app is one FastAPI process. These steps split it into the pieces on the architecture slide: a browser, an App Runner UI, a Creative Director runtime, one runtime per specialist, Bedrock, a private S3 bucket behind CloudFront, and AgentCore Gateway for search and Notion. The brief, the verdict, the five-round loop, and the Notion page stay as they are in the repo.

Sign in to the AWS Management Console. In the top bar, set the region to `us-east-1` before you create anything. Bedrock image models are not in every region. Every resource in this document uses that same region. The account id is on the account menu at the top right. You will paste it into the bucket name.

Do not type secret values into the repo. Type them only into Secrets Manager.

## What you are creating

| Console service | Name | Job |
| --- | --- | --- |
| S3 | `creative-studio-runs-<account-id>` | Private images and run files |
| CloudFront | one distribution | Stable image URL for the site and the Notion page |
| Secrets Manager | `creative-studio/app` | Passcode, model ids, Tavily key, Notion token |
| IAM | eight roles | One role per runtime, plus the UI and the Gateway |
| AgentCore Gateway | `creative-studio-gateway` | Tavily search and the Notion tool |
| AgentCore | six runtimes | Director plus Strategist, Copywriter, Critic, Designer, Project Manager |
| App Runner | `creative-studio-ui` | Passcode, brief, progress, results. The browser talks only to this service. |
| CloudWatch | one log group per runtime | Traces and the outcome metric |

Keep these behaviors from the running app. They are already tested.

- The Director is the only caller. Specialists do not call each other.
- The round cap is 5. The best version is kept. The Project Manager runs only after a person approves a Critic verdict of `APPROVED`.
- `APPROVED` pairs only with redo `none`. Scores are 1–5. Feedback is under 300 characters.
- The Strategist returns 3–5 sourced insights, or `SEARCH_UNAVAILABLE`.
- The Copywriter returns exactly 3 captions.
- The Designer prompt bans real faces, other brands' logos, and text. One safer retry, then an empty list.
- Image keys are `campaigns/<run_id>/<round>-<n>.png`. The reply is `{url, prompt}`.
- The Notion page starts with "Needs review" and is reused only when the body contains this run id.
- Each specialist call may take 300 seconds.

## 1. Confirm the region

1. Open the console.
2. In the top bar, open the region menu.
3. Choose **US East (N. Virginia) us-east-1**.
4. Open the account menu and copy the account id. You need it for the bucket name.

Check: the region in the top bar reads `us-east-1` on every page you open after this.

## 2. Bedrock models

In commercial regions, most models turn on the first time you invoke them. There is no access request to submit. The **Model access** page applies to AWS GovCloud (US). This build is not GovCloud.

1. Open the [Amazon Bedrock console](https://console.aws.amazon.com/bedrock/).
2. Confirm the region is still `us-east-1`.
3. In the left pane, choose **Model catalog**.
4. Open a text model. A Nova text model or Claude Haiku is enough for captions and the verdict. Copy the model id. That value is `TEXT_MODEL`. The Copywriter, Critic, Strategist, and Project Manager all use it.
5. If the model is Anthropic and this account has never used Anthropic in Bedrock, complete the first-time use form on that model page before you continue. If the organization management account already submitted it, you can skip the form.
6. Back in **Model catalog**, open an image model. The slide names Stability or Nova Canvas. Nova Canvas is `amazon.nova-canvas-v1:0` where that model is listed. Copy the model id. That value is `IMAGE_MODEL`.
7. Open each chosen model in the playground once, so the account subscription starts. Do not save the playground prompt.

Check: both models open in the playground without an access error. Write the two model ids down. You paste them into the secret in step 4. If you later choose a cross-region profile (`us.`, `eu.`, `apac.`, or `global.`), the model must be available in every region that profile can use.

## 3. Private bucket

1. Open the [S3 console](https://s3.console.aws.amazon.com/s3/home).
2. Choose **Create bucket**.
3. **Bucket name:** `creative-studio-runs-` plus the account id. This name is `RUN_BUCKET`.
4. **AWS Region:** US East (N. Virginia).
5. **Object Ownership:** ACLs disabled.
6. **Block Public Access settings for this bucket:** leave **Block all public access** on.
7. **Bucket Versioning:** Disable.
8. **Default encryption:** SSE-S3.
9. Choose **Create bucket**.

The app uses these keys. You do not create the folders by hand. The first upload creates them.

- Image: `campaigns/<run_id>/<round>-<n>.png`
- Run file: `runs/<run_id>.json`

Check: the bucket page shows **Block all public access** as On. Opening the bucket URL in a browser does not list objects.

## 4. CloudFront in front of the bucket

A URL signed by a runtime role expires when that role's session expires, which is hours. The Notion page has to open for a reviewer after the run. The image URL stored in the reply is the CloudFront URL, not a short-lived presigned URL and not the raw S3 URL.

1. Open the [CloudFront console](https://console.aws.amazon.com/cloudfront/v4/home).
2. Choose **Create distribution**.
3. **Origin domain:** select the bucket from step 3. Do not paste the website endpoint.
4. **Origin access:** **Origin access control settings (recommended)**.
5. Choose **Create new OAC**. Name it `creative-studio-oac`. Leave **Sign requests** selected. Origin type is S3. Create the control, then select it.
6. **Viewer protocol policy:** Redirect HTTP to HTTPS.
7. **Allowed HTTP methods:** GET, HEAD.
8. **Cache policy:** CachingOptimized is fine for the PNGs.
9. Choose **Create distribution**.
10. On the distribution page, copy the **Distribution domain name**. The image URL the app stores is `https://<that-domain>/campaigns/<run_id>/<round>-<n>.png`.
11. On the same page, copy the S3 bucket policy the console shows for this origin. It allows `s3:GetObject` only for this distribution.
12. Open the bucket in S3. **Permissions**, **Bucket policy**, **Edit**. Paste that policy. Save.

Wait until the distribution status is **Enabled**. The first deploy takes several minutes.

Check: the CloudFront URL of a path that does not exist returns 403 from S3 through CloudFront, not a public bucket listing. The raw S3 object URL also returns 403.

## 5. Secret

1. Open the [Secrets Manager console](https://console.aws.amazon.com/secretsmanager/).
2. Choose **Store a new secret**.
3. **Secret type:** Other type of secret.
4. **Key/value** pairs. Add one row per key. Type the values here. Do not put them in git.

| Key | Value you type | Who may read it |
| --- | --- | --- |
| `APP_PASSCODE` | The passcode for the first screen | UI role only |
| `SEARCH_API_KEY` | The Tavily key | Gateway role only |
| `NOTION_TOKEN` | The Notion integration secret | Gateway role only |
| `NOTION_PARENT_PAGE_ID` | The parent page id | Gateway role only |
| `TEXT_MODEL` | The text model id from step 2 | Copywriter, Critic, Strategist, Project Manager |
| `IMAGE_MODEL` | The image model id from step 2 | Designer role only |
| `IMAGE_QUALITY` | `high`, or `low` / `medium` / `auto` if the image model uses it | Designer |
| `IMAGE_COUNT` | `1` until a full run works | Designer |

5. **Encryption key:** the AWS managed key.
6. **Secret name:** `creative-studio/app`.
7. Leave automatic rotation off. These are not database passwords.
8. Choose **Store**.

There is no `OPENAI_API_KEY`, no `BLOB_READ_WRITE_TOKEN`, and, after SigV4 is on, no `AGENT_TOKEN`.

Check: open the secret, choose **Retrieve secret value**, and confirm the eight keys are present. Close the page.

## 6. Roles

Open the [IAM console](https://console.aws.amazon.com/iam/). For each role: **Roles**, **Create role**, **Custom trust policy**, paste the trust JSON, then add an inline policy with only the actions in the table. Do not attach `AdministratorAccess`.

AgentCore roles use this trust. Replace nothing if you are in the same account. The service principal is `bedrock-agentcore.amazonaws.com`.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": { "Service": "bedrock-agentcore.amazonaws.com" },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

The UI role runs on App Runner. Its trust principal is `tasks.apprunner.amazonaws.com`, not AgentCore.

| Role name | Trust | Inline policy allows |
| --- | --- | --- |
| `creative-studio-ui` | `tasks.apprunner.amazonaws.com` | `secretsmanager:GetSecretValue` on `creative-studio/app`. `s3:GetObject` and `s3:PutObject` on `runs/*` only. `bedrock-agentcore:InvokeAgentRuntime` on the Director runtime only, after that runtime exists. You add that last line in step 9. |
| `creative-studio-director` | AgentCore | `s3:GetObject` and `s3:PutObject` on `runs/*`. `bedrock-agentcore:InvokeAgentRuntime` on the five specialist runtimes only, after they exist. You add those lines in step 8. |
| `creative-studio-strategist` | AgentCore | `bedrock:InvokeModel` on `TEXT_MODEL` only if that graph calls a model. `bedrock-agentcore:InvokeGateway` on `creative-studio-gateway` only. |
| `creative-studio-copywriter` | AgentCore | `bedrock:InvokeModel` on the text model id. |
| `creative-studio-critic` | AgentCore | `bedrock:InvokeModel` on the text model id. |
| `creative-studio-designer` | AgentCore | `bedrock:InvokeModel` on the image model id. `s3:PutObject` on `campaigns/*` in `RUN_BUCKET`. |
| `creative-studio-pm` | AgentCore | `bedrock-agentcore:InvokeGateway` on `creative-studio-gateway` only. |
| `creative-studio-gateway` | AgentCore | `secretsmanager:GetSecretValue` on `creative-studio/app`. |

Scope every resource to the bucket ARN, the secret ARN, or the runtime ARN. A policy that uses `*` for both action and resource does not pass the check.

The UI role cannot call a specialist. A specialist role cannot call another specialist. The Director is the only A2A client.

Check: open each role. The trust policy names the service in the table. The permissions tab shows one inline policy and no administrator policy.

## 7. Gateway

Search and Notion leave the specialist processes. AgentCore Gateway is the only caller of Tavily and of `https://api.notion.com`.

1. Open the [AgentCore console](https://console.aws.amazon.com/bedrock-agentcore/home#).
2. Confirm the region is `us-east-1`.
3. In the left pane, under **Resources**, choose **Gateways**.
4. Choose **Create gateway**.
5. **Gateway name:** `creative-studio-gateway`.
6. **Description:** Search and Notion for Creative Studio.
7. Leave semantic search off. You have two tools, and the callers know which one to use.
8. **Inbound authorization:** IAM. That is SigV4. Do not choose a Cognito JWT for this build.
9. **Permissions:** use the existing role `creative-studio-gateway`.
10. Create the gateway.
11. Copy the gateway URL. That value is `MCP_URL`.

Add two targets on the gateway page. The console adds targets on the same flow or from the gateway's **Targets** tab.

**Search target**

- Name: `tavily-search`.
- Type: REST API.
- Endpoint: `https://api.tavily.com/search`.
- Method: POST.
- Outbound auth: API key. The key is `SEARCH_API_KEY` from the secret. The header the target sends is `Authorization: Bearer <SEARCH_API_KEY>`.
- The body the Strategist sends is the same query it builds today from brand, product, and audience, with `max_results` 5.
- Timeout: 30 seconds.

**Notion target**

- Name: `create-campaign-page`.
- Type: REST API to `https://api.notion.com/v1`, or a Lambda that runs the tool in `notion/server.py` if the console cannot hold the page-reuse rule.
- Outbound auth: the Notion token from the secret.
- Header `Notion-Version`: `2022-06-28`.
- Timeout: 30 seconds.
- The page body still starts with "Needs review", then Brief, Captions, Image, Timeline, and the run id. A second call reuses a page only when the body contains this run id. That rule stays in the tool. Do not drop it to fit a simpler target form.

The Project Manager calls `MCP_URL`. It does not call the UI host. The UI service does not mount `/mcp`.

Check: on the gateway page, both targets are listed. An unsigned request to the gateway URL in a browser returns 403.

## 8. Five specialist runtimes

Build a container image for each specialist and push it to ECR in `us-east-1` before you use the console. The image contains that agent's code only.

| Runtime name | Image contains | Role |
| --- | --- | --- |
| `creative-studio-strategist` | `agents/strategist/graph.py` | `creative-studio-strategist` |
| `creative-studio-copywriter` | `agents/copywriter/`, including the skill file | `creative-studio-copywriter` |
| `creative-studio-critic` | `agents/critic/graph.py`, `common/contract.py` | `creative-studio-critic` |
| `creative-studio-designer` | `agents/designer/graph.py` | `creative-studio-designer` |
| `creative-studio-pm` | `agents/pm/graph.py` | `creative-studio-pm` |

For each one:

1. In the AgentCore console, choose **Agents**.
2. Choose **Create Host agent (runtime)**.
3. **Name:** the runtime name from the table.
4. **Compute type:** microVMs.
5. **Platform version:** V2.
6. **Agent/tool source:** the ECR image URI.
7. **Inbound auth:** IAM.
8. **Execution role:** the matching role from the table.
9. **Environment variables:** `TEXT_MODEL`, `IMAGE_MODEL`, `IMAGE_COUNT`, `IMAGE_QUALITY`, `MCP_URL`, and `RUN_BUCKET` as that agent needs them. Point model values at the secret, or paste the model ids. Do not paste the Notion token or the Tavily key into a specialist's environment. Those stay on the Gateway role.
10. Set the timeout to at least 300 seconds.
11. Choose **Create runtime**.

Copy each runtime's endpoint URL into `config/agents.yaml` in the Director project only. The UI image does not contain that file.

Then edit `creative-studio-director`'s inline policy so `bedrock-agentcore:InvokeAgentRuntime` lists these five runtime ARNs and no others.

`POST /` on a specialist requires SigV4. The agent card can stay readable. The code change that drops the bearer token is in the CLI document's Director section and below.

Check: each runtime's page shows a healthy endpoint. Opening `POST /` in a browser, with no signature, returns 401 or 403.

## 9. Director runtime

The code for this runtime is `director/loop.py`, `director/client.py`, and `common/contract.py`. One call advances one specialist.

1. Create the runtime the same way as step 8.
2. **Name:** `creative-studio-director`.
3. **Inbound auth:** IAM.
4. **Execution role:** `creative-studio-director`.
5. Timeout: at least 300 seconds.
6. Environment: `RUN_BUCKET`, and the five specialist URLs if they are not baked into `config/agents.yaml`.

On one invocation the runtime:

1. Loads `runs/<run_id>.json`. Missing object returns 404.
2. Stops if `run_status` is `cancelled`.
3. Runs `advance` once, signed with SigV4.
4. Parses the Critic with `Verdict`. An invalid verdict is retried once, then the run ends `CRITIC_FORMAT_ERROR` and does not spend a round. An approval that also asks for a rewrite is rejected immediately.
5. Writes the same S3 key.
6. Returns the work JSON.

Edit `creative-studio-ui`'s inline policy so it may invoke this Director runtime and no specialist.

Check: the Director page shows a healthy endpoint. Its role policy lists five specialist ARNs.

## 10. Code the console cannot do

The console does not change the Python. Make these edits in the repo, then rebuild the images and, in each runtime's page, point the runtime at the new image.

**Copywriter and Critic.** Replace `ChatOpenAI` with `ChatBedrockConverse` from `langchain-aws`. The model id is `TEXT_MODEL`. The skill file still ships with the Copywriter. Banned words still come from the brief. Round 1 still sends empty feedback.

**Strategist.** Delete the direct call to `https://api.tavily.com`. Call the Gateway search target with SigV4. Still drop a result with no URL, keep at most 5, and return `SEARCH_UNAVAILABLE` when fewer than 3 remain.

**Designer.** Replace the OpenAI image call and the Blob upload.

1. Keep `image_prompt`, including the bans.
2. Invoke `IMAGE_MODEL`.
3. On failure, invoke once more with the prompt plus the `SAFER` string.
4. Put the PNG at `campaigns/<run_id>/<round>-<n>.png`.
5. Return the CloudFront URL from step 4 as `url`. Return no bytes.
6. If the second attempt fails, return an empty list and `image generation failed`.

`IMAGE_COUNT` still comes from the secret, not from the number on the brief.

**Project Manager.** `mcp_url()` returns `MCP_URL`. The timeline and the title stay. A Notion failure still returns the timeline and `notion_error`.

**Director client.** Remove the `Authorization: Bearer <AGENT_TOKEN>` header. Sign with the runtime role.

**UI.** Remove the agent mounts and `/mcp` from `app/main.py`. Leave `/health`, `/api/passcode`, `/api/runs`, and the static files. `app/runs.py` no longer writes a local file. Create and `/next` go through the Director, which owns `runs/<run_id>.json`.

Check, on your machine, with fakes:

```bash
env -u OPENAI_API_KEY python -m pytest -q
```

## 11. UI on App Runner

Build the site first. `web/out` is gitignored, so the image must contain it.

```bash
cd web
npm install
npm run build
cd ..
```

Push the UI image to ECR. The container command is `uvicorn app.main:app --host 0.0.0.0 --port 8000`.

1. Open the [App Runner console](https://console.aws.amazon.com/apprunner/).
2. Choose **Create service**.
3. **Source:** Container registry, Amazon ECR, the UI image.
4. **Deployment settings:** Manual, until the first campaign works.
5. **Service name:** `creative-studio-ui`.
6. **Port:** `8000`.
7. **Health check:** HTTP, path `/health`.
8. **Request timeout:** above 300 seconds. One `/next` waits on one specialist.
9. **Security**, **Instance role:** `creative-studio-ui`.
10. **Environment variables:** `PUBLIC_URL` can wait until the service has a URL. Add `RUN_BUCKET`. The passcode is read from the secret, not from a plain environment variable.
11. Create the service.
12. When the status is **Running**, copy the default domain.
13. Update the service and set `PUBLIC_URL` to `https://<that-domain>`.

Check: open `https://<domain>/health` with no cookie. The body is `{"status": "ok"}`. `POST /api/runs` without the cookie returns 401. The passcode screen loads.

## 12. Logs

1. Open the [CloudWatch console](https://console.aws.amazon.com/cloudwatch/).
2. Under **Logs**, **Log groups**, confirm one group per runtime and one for the Gateway. AgentCore creates these when the runtime runs. If a group is missing, open that runtime in the AgentCore console and turn on tracing, then invoke it once.
3. Open the Director's log group. A test call should show the run id, the agent name, the round, and the latency.
4. Choose **Logs Insights**. Select all six groups. Run a query for `NOTION_TOKEN` and for `SEARCH_API_KEY`.

The log line for a call is the run id, the agent name, the round, the latency, and the outcome when the run has finished. It does not include the brief, the captions, or any secret.

For the outcome metric: **Metrics**, **All metrics**, **Create metric** from the log group, with the outcome string as the only dimension. Do not use the run id as a dimension.

Check: Logs Insights returns no rows for the two secret names.

## 13. Order

Do the console work in this order. Later pages need ARNs from earlier pages.

1. Region, models, bucket, CloudFront, secret, roles.
2. Gateway and both targets. Create a test Notion page under the parent page.
3. Five specialist runtimes. Then add their ARNs to the Director role.
4. Director runtime. Then add its ARN to the UI role.
5. Rebuild images after the code edits. Update each runtime to the new image.
6. App Runner. Then one campaign with `IMAGE_COUNT` set to `1`.

You should see a CloudFront image, three captions, a verdict, and a Notion page whose body contains the run id.

## 14. Prove it in the console

Use a brief you can throw away.

| Check | Where you click | What you should see |
| --- | --- | --- |
| Passcode | The service URL | A wrong code stays on the card. The real code opens the brief. |
| Agents are closed | The specialist URL in a browser | 401 or 403 |
| Search failure | Gateway, search target, disable it, start a run | `SEARCH_UNAVAILABLE`, then captions, no invented sources |
| Bad verdict | A Critic image that returns approval and redo `copy` | `CRITIC_FORMAT_ERROR`. No Notion page |
| Five caption rejections | A Critic image that always asks for a copy redo | `MAX_REVISIONS_REACHED`. The Designer log group has no line for that run |
| Image failure | IAM, Designer role, remove `bedrock:InvokeModel`, then put it back | `IMAGES_MISSING`, captions kept, Notion page still created |
| Notion failure | Secret, a wrong `NOTION_PARENT_PAGE_ID`, then put the real id back | Timeline present, `NOTION_SYNC_FAILED` |
| New UI instance | App Runner, pause the service is not required. Run two steps far enough apart that a new instance starts | The second step finds the same run. It does not 404 |
| Secrets in logs | CloudWatch Logs Insights | No hit for the Notion token or the search key |

On your machine, `env -u OPENAI_API_KEY python -m pytest -q` still passes. The suite uses fakes. It does not call Bedrock.

## Settings

| Setting | Where you type it |
| --- | --- |
| `TEXT_MODEL` | Secret, and the text runtimes |
| `IMAGE_MODEL` | Secret, and the Designer runtime |
| `IMAGE_QUALITY` | Secret |
| `IMAGE_COUNT` | Secret. The Designer reads this, not the form |
| `SEARCH_API_KEY` | Secret. Gateway outbound auth only |
| `NOTION_TOKEN` | Secret. Gateway outbound auth only |
| `NOTION_PARENT_PAGE_ID` | Secret. Gateway only |
| `APP_PASSCODE` | Secret. UI role only |
| `PUBLIC_URL` | App Runner environment, after the domain exists |
| `RUN_BUCKET` | UI, Director, and Designer environment |
| `MCP_URL` | Strategist and Project Manager environment |
| `OPENAI_API_KEY` | Do not create |
| `BLOB_READ_WRITE_TOKEN` | Do not create |
| `AGENT_TOKEN` | Do not create once SigV4 is on |

## What this does not change

- The current app already stores an estimate from text-token and image-token rates. This console plan does not add another cost source.
- Five caption rejections still skip the Designer.
- `image_match` is still unmeasured.
- The form's image count still does not drive generation.
- Posting to Instagram, accounts, and a mobile app stay out of this release.

## Related documents

- [Creative Studio on AWS.md](Creative%20Studio%20on%20AWS.md)
- [Creative Studio AWS high-level design.md](Creative%20Studio%20AWS%20high-level%20design.md)
- `docs/Architecture/Creative Studio high-level design (HLD).md`
- `docs/PRD/Creative Studio product requirements (PRD).md`
- `docs/BRD/Creative Studio business requirements (BRD).md`
- `docs/UI-UX/Creative Studio wireframes.md`
- `docs/Testing/Creative Studio testing.md`
- `README.md`
