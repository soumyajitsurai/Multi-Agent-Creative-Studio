# Creative Studio — AWS practice prompts

Follow these prompts, one at a time. Paste one prompt. Run its check yourself. Then stop. Do not paste the next prompt until that check passes.

Work only inside `creative-studio-aws/`. Do not change the existing Creative Studio app.

Code prompts do not deploy, commit, or call Bedrock, S3, Tavily, or Notion. You type secrets into `.env` yourself. Prompts use setting names only.

Library calls are in `aws-library-notes.md` in this folder. Copy the call that prompt names. Do not look up a different package.

Run tests from the project folder, the folder that contains `common/` and `tests/`, with `python -m pytest -q`.

Each step has three sections: purpose, Prompt, and Expected outcome.

Console steps start at prompt 35. Those are for you in the AWS console. Do not paste them into the agent.

## 1. Folder

### purpose

Give the AWS app its own folder and keep secrets out of git.

### Prompt

```
Create a folder named creative-studio-aws next to the existing
Creative Studio folder. Run git init inside it.
Add a .gitignore for .env, .env.local, .venv/, .data/, .aws/,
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
Inside creative-studio-aws, create the virtual environment with
/opt/homebrew/bin/python3.12 -m venv .venv
Do not use Anaconda, Miniconda, or conda.
Do not install packages. Do not add other files.
```

### Expected outcome

`source .venv/bin/activate`, then `python -c "import sys; print(sys.version)"` starts with `3.12`. `pyvenv.cfg` shows a Homebrew or python.org path.


## 3. Install the packages

### purpose

Install the AWS app libraries and pin those packages.

### Prompt

```
With .venv active, install these packages and nothing else:
fastapi uvicorn pydantic python-dotenv pyyaml httpx langgraph
langchain-core langchain-aws boto3 "a2a-sdk[http-server]" fastmcp
Write requirements.txt with only these packages, each pinned with ==.
Do not list their dependencies.
Write requirements-dev.txt as "-r requirements.txt" plus pytest.
Install pytest.
Do not install langchain-openai, openai, or vercel.
Do not write application code.
```

### Expected outcome

`requirements.txt` contains `==`. `python -c "import fastapi, langgraph, langchain_aws, boto3"` prints nothing.


## 4. Example env file

### purpose

List every setting name so secrets are typed later, not written into the repo.

### Prompt

```
Add .env.example with these names and no secrets.
TEXT_MODEL=
IMAGE_MODEL=
IMAGE_QUALITY=high
IMAGE_COUNT=1
AWS_REGION=us-east-1
AWS_AUTH=off
PUBLIC_URL=http://localhost:8000
RUN_BUCKET=
IMAGE_BASE_URL=
MCP_URL=
Leave every other value empty:
SEARCH_API_KEY, NOTION_TOKEN, NOTION_PARENT_PAGE_ID, APP_PASSCODE.
Do not add OPENAI_API_KEY, BLOB_READ_WRITE_TOKEN, or AGENT_TOKEN.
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
From the project folder, run python -m pytest -q and show the output.
Do nothing else.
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
A score of exactly 0 is stored as 1.
redo words are accepted in any case.
If feedback arrives as a notes object, join the notes into one sentence.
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
a missing field, a score out of range, a score of 0 stored as 1,
an unknown verdict, APPROVED that still asks for a redo, and plain text.
From the project folder, run python -m pytest -q. Do not call a model.
```

### Expected outcome

at least 8 tests passed.


## 9. One LangGraph graph

### purpose

Prove one LangGraph node can call ChatBedrockConverse before any agent is built.

### Prompt

```
Add scripts/hello_model.py.
Copy the text-model graph from aws-library-notes.md in the AWS-Implementation folder.
The node reads TEXT_MODEL and AWS_REGION from the environment.
Send exactly this text: Write one upbeat sentence about a coffee shop.
Do not call Bedrock from the test.
Add a test that uses a fake chat model and asserts the reply text.
From the project folder, run python -m pytest -q.
```

### Expected outcome

pytest passes. The test does not import a real Bedrock client.


## 10. Health route

### purpose

Serve a health check before any agent exists.

### Prompt

```
Add app/main.py with a FastAPI app named app.
GET /health returns {"status": "ok"}.
Do nothing else.
```

### Expected outcome

with the app running, open /health and see {"status": "ok"}.


## 11. Request gate

### purpose

Close specialist calls unless the process is in local test mode or the call is signed.

### Prompt

```
Add common/auth.py.
When AWS_AUTH is off, POST /a2a and POST /mcp require the header
X-Test-Signature: ok. Anything else on those POSTs returns 401.
When AWS_AUTH is iam, those POSTs require an Authorization header
produced by the signer in aws-library-notes.md. Do not implement a
second scheme.
GET /health stays open.
Add a test for the missing header and for X-Test-Signature: ok
with AWS_AUTH=off.
From the project folder, run python -m pytest -q.
Do not call AWS.
```

### Expected outcome

the missing-header test sees 401. The signed test header sees a pass. `/health` is still open.


## 12. Critic card

### purpose

Mount one A2A card so the other four can copy it.

### Prompt

```
Mount a Critic A2A app at /a2a/critic.
The card is open. POST / is behind the gate from prompt 11.
The POST handler can return {"ok": true} for now.
Add a test that the card loads with no signature, and POST without
the test header returns 401 when AWS_AUTH is off.
From the project folder, run python -m pytest -q.
```

### Expected outcome

the card test passes and the unsigned POST is 401.


## 13. The other four cards

### purpose

Mount the remaining specialists the same way.

### Prompt

```
Mount Strategist, Copywriter, Designer, and Project Manager
at /a2a/strategist, /a2a/copywriter, /a2a/designer, and /a2a/pm.
Same card and same gate as the Critic. POST may return {"ok": true}.
Test one open card and one 401.
From the project folder, run python -m pytest -q.
```

### Expected outcome

five card routes exist. One unsigned POST returns 401.


## 14. Copywriter skill file

### purpose

Put the caption rules in a file the graph can read.

### Prompt

```
Add agents/copywriter/skills/instagram-copywriting/SKILL.md.
Rules: one or two sentences, at most 150 characters before hashtags,
three to five hashtags.
Do not list banned words. Those come from the brief.
Do nothing else.
```

### Expected outcome

the file exists and does not name a banned word.


## 15. Copywriter graph

### purpose

Return exactly three captions from the skill file and the brief.

### Prompt

```
Add the Copywriter graph. Read the skill file.
Call ChatBedrockConverse the way aws-library-notes.md shows.
Round 1 sends empty feedback. A redo includes the Critic feedback
and says to change only that.
Return exactly 3 captions. Fold a hashtag-only line onto the caption
above it. One retry if the count is still wrong.
Wire POST /a2a/copywriter to this graph.
Test with a fake chat model: three captions, and a redo that includes
the feedback. From the project folder, run python -m pytest -q.
Do not call Bedrock.
```

### Expected outcome

both tests pass. The banned word from the brief is in the prompt the fake model received.


## 16. Critic graph

### purpose

Score the work and return one verdict object.

### Prompt

```
Add the Critic graph. Call ChatBedrockConverse the way the notes show.
The reply must validate with parse_verdict.
Ask for tone, banned words, on-topic captions, and image match.
Wire POST /a2a/critic to this graph.
Test with a fake model that returns a fenced verdict.
From the project folder, run python -m pytest -q.
Do not call Bedrock.
```

### Expected outcome

the test stores a valid verdict. An approval with redo `copy` is not stored as APPROVED.


## 17. Director client

### purpose

Call one specialist and read one JSON object back.

### Prompt

```
Add director/client.py and config/agents.yaml.
The yaml maps strategist, copywriter, designer, critic, and pm
to http://localhost:8000/a2a/<name>.
When AWS_AUTH is off, send X-Test-Signature: ok.
When AWS_AUTH is iam, sign with the signer in aws-library-notes.md.
Timeout is 300 seconds.
Test with a fake transport. From the project folder, run python -m pytest -q.
Do not call AWS.
```

### Expected outcome

the fake transport receives the test header and the client returns one JSON object.


## 18. One Director step

### purpose

Advance a run by exactly one specialist.

### Prompt

```
Add director/loop.py with one function that calls the client once
and appends that reply to the run.
Do not add the revision cap yet.
Test that one call records one step.
From the project folder, run python -m pytest -q.
```

### Expected outcome

the test sees one step and one client call.


## 19. Revision loop

### purpose

Let the Critic send work back, and stop at five rounds.

### Prompt

```
In director/loop.py set ROUND_CAP to 5.
Order is Strategist, then Copywriter, then Critic.
redo copy runs the Copywriter again.
redo image runs the Designer and leaves the captions.
redo both runs the Copywriter, then the Designer.
Images run only after the captions are approved, unless skip_images
is set, in which case the Designer is never called.
At round 5 without approval, keep the highest-scoring version,
set MAX_REVISIONS_REACHED, and still continue to the Project Manager
when that agent exists.
An invalid verdict is retried once, then CRITIC_FORMAT_ERROR,
and that round is not spent.
Test: one revision then approval, and five caption rejections with
no Designer call.
From the project folder, run python -m pytest -q.
```

### Expected outcome

both tests pass. The five-rejection run does not call the Designer.


## 20. The other outcomes

### purpose

Name every failure the loop can stop on.

### Prompt

```
Make the loop return these outcomes and no others for failures:
AGENT_TIMEOUT after pauses of 2 seconds then 5 seconds,
AGENT_ERROR when a specialist raises,
BAD_REPLY when the reply is not the expected shape,
IMAGES_MISSING when the Designer returns no images,
NOTION_SYNC_FAILED when the Project Manager returns notion_error.
SEARCH_UNAVAILABLE does not fail the run.
The timeout test must not sleep.
From the project folder, run python -m pytest -q.
```

### Expected outcome

each outcome has a test, and the timeout test does not wait 2 seconds.


## 21. Command line

### purpose

Run the same loop from the terminal.

### Prompt

```
Add python -m director.
It reads a brief JSON path and optional --skip-images.
It calls the loop until an outcome exists.
Test --skip-images with fakes. From the project folder, run python -m pytest -q.
Do not call Bedrock.
```

### Expected outcome

the test finishes without a Designer call.


## 22. Run routes

### purpose

Save the run where a new process can read it.

### Prompt

```
Add app/runs.py.
POST /api/runs creates a run.
POST /api/runs/{id}/next calls the Director once.
POST /api/runs/{id}/cancel sets run_status to cancelled and later
next calls do not advance it.
When RUN_BUCKET is empty, store runs/<id>.json under .data/runs/.
When RUN_BUCKET is set, use the run-file calls in aws-library-notes.md.
Tests leave RUN_BUCKET empty.
From the project folder, run python -m pytest -q.
Do not call S3.
```

### Expected outcome

a test creates a run, advances it once, and reads the same JSON back from `.data/runs/`.


## 23. Notion tool

### purpose

Create the campaign page from one tool, ready for the Gateway to host.

### Prompt

```
Add notion/server.py as its own FastMCP app named notion.
One tool, create_campaign_page(title, brief, captions, image_urls,
timeline, run_id).
The page is a child of NOTION_PARENT_PAGE_ID.
The body starts with Needs review, then Brief, Captions, Image,
Timeline, and the run id.
Reuse a page only when its body contains this run id.
Notion-Version is 2022-06-28. Timeout is 30 seconds.
Do not mount this app on the UI.
Test the body text with a fake Notion client.
From the project folder, run python -m pytest -q.
Do not call Notion.
```

### Expected outcome

the test sees Needs review and the run id. `app/main.py` does not mount `/mcp`.


## 24. Project Manager

### purpose

Build the timeline, then ask the Notion tool.

### Prompt

```
Add the Project Manager graph.
Timeline, earliest first, from the launch date:
Prepare the images seven days before,
Review the captions five days before,
Schedule the posts two days before,
Publish the campaign on the launch date.
Title is the brand or the product, then the local time.
Call the Notion tool at MCP_URL. Do not call localhost/mcp.
On failure, keep the timeline and set notion_error.
Wire POST /a2a/pm to this graph.
Test the dates and a fake Notion failure.
From the project folder, run python -m pytest -q.
```

### Expected outcome

the dates match, and the failure test keeps the timeline.


## 25. Passcode

### purpose

Close the run routes with the same cookie the current app uses.

### Prompt

```
POST /api/passcode compares the body to APP_PASSCODE with a
constant-time compare. A match sets an httpOnly cookie named passcode.
Every /api/runs route returns 401 without that cookie.
/health stays open.
Test a wrong code, a right code, and a run call with no cookie.
From the project folder, run python -m pytest -q.
```

### Expected outcome

the wrong code does not set the cookie. The run call without a cookie is 401.


## 26. Website shell

### purpose

Put the passcode and the brief on one page.

### Prompt

```
Add a Next.js app in web/ that exports a static site to web/out.
One page. Screens for now: passcode and new campaign.
Colors from docs/interface.md in the existing Creative Studio repo:
page #f4f2f5, ink #2c2433, plum #6d3558, white cards.
Wordmark is a plum circle with a white C.
The passcode pill says Locked. The brief pill says Ready.
Fields: brand, product, audience, voice, banned words, launch date,
images locked at 1.
Start posts the brief. Do not add progress or results yet.
Do not call AWS.
```

### Expected outcome

`npm run build` writes `web/out`. The passcode card and the brief form are in that build.


## 27. Progress page

### purpose

Show the round and the read-only brief while a run is in flight.

### Prompt

```
Add the progress screen.
Pill says Running.
Five steps: Strategist, Copywriter, Designer, Critic, Project Manager.
Waiting is an empty gray circle. Working is a plum ring.
Done is a filled plum circle.
The brief is read-only.
Show the last Critic note, or None yet.
No cancel button.
Do not add results yet.
```

### Expected outcome

the built page shows the five steps and a read-only brief.


## 28. Results and past runs

### purpose

Show the finished campaign and the list of runs.

### Prompt

```
Add the results screen and the past-runs screen.
Results pill is the outcome, plum only when it is APPROVED.
Left: locked brief, three scores, Open in Notion.
The Notion control is disabled when there is no page URL.
Right: image, captions with Copy, trends.
Empty pieces say None yet.
Past runs pill says Archive. Each row is brand, outcome, and cost.
A row opens that run. An empty list says No runs yet.
Edit and rerun fills the brief form.
```

### Expected outcome

you can open a past run from the built page's markup, and the Notion control is present.


## 29. Designer prompt

### purpose

Write the image prompt before any image call or upload.

### Prompt

```
Add the Designer graph's prompt step only.
Build one image prompt from the brief and the approved captions:
product, setting, mood, no real faces, no other brands' logos,
no text in the picture.
Do not call Bedrock. Do not upload.
Test the prompt text. From the project folder, run python -m pytest -q.
```

### Expected outcome

the test sees the product name and the bans on faces, logos, and text.


## 30. Designer image and S3

### purpose

Generate the images, store them, and return links instead of bytes.

### Prompt

```
Finish the Designer graph.
Copy the image-model call and the PNG store call from aws-library-notes.md.
Object key is campaigns/<run_id>/<round>-<n>.png.
Return {url, prompt}. Do not return the bytes.
One safer retry using the SAFER string, then an empty list and error.
Wire it to /a2a/designer.
Tests use a fake Bedrock client and a fake S3 client.
From the project folder, run python -m pytest -q.
Do not call Bedrock or S3.
```

### Expected outcome

pytest passes with no network. A failed second attempt returns an empty image list.


## 31. Strategist

### purpose

Fetch sourced trends through the Gateway, or stop with an empty result when search fails.

### Prompt

```
Add agents/strategist/graph.py.
Call the search target at MCP_URL. Do not call https://api.tavily.com
from this process.
Return 3 to 5 insights, each with text and a URL, plus the brief's voice
as the tone.
Drop a result with no URL. Fewer than 3 is SEARCH_UNAVAILABLE
and empty lists. Do not invent a trend.
Wire it to /a2a/strategist.
Test a fake success and a fake HTTP 500.
From the project folder, run python -m pytest -q.
```

### Expected outcome

both tests pass. The success test drops a result that has no URL.


## 32. Failure tests

### purpose

Prove each forced failure ends on the matching outcome and is kept in the saved run.

### Prompt

```
Add one test per outcome: AGENT_TIMEOUT, AGENT_ERROR, BAD_REPLY,
CRITIC_FORMAT_ERROR, IMAGES_MISSING, NOTION_SYNC_FAILED,
MAX_REVISIONS_REACHED.
The saved run keeps each reply, verdict, timing, and cost.
Cost may stay 0.
From the project folder, run python -m pytest -q. No real network.
```

### Expected outcome

those tests pass.


## 33. README

### purpose

Leave an engineer enough in one file to run the app locally.

### Prompt

```
Write README.md for an engineer: what the app does, the folder layout,
how to create the venv with Homebrew Python 3.12, how to run it locally
with AWS_AUTH=off, how the passcode works, the verdict, and the outcome codes.
Say that Bedrock, S3, and the Gateway are used only when the settings
are filled.
No keys and no account ids.
```

### Expected outcome

you can follow the local run section without opening another file.


## 34. Secret scan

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


## 35. Region and model ids

### purpose

Pick the region and copy the two model ids you will type into the secret.

### Prompt

```
In the AWS console, set the region to us-east-1.
Open Amazon Bedrock, Model catalog.
Copy the model id of one Nova or Claude Haiku text model.
Copy the model id of Nova Canvas, or a Stability image model
if Nova Canvas is not listed.
Open each once in the playground so the account can call it.
If the text model is Anthropic, complete the first-time use form
when the page shows it.
Do not create a bucket yet.
```

### Expected outcome

you have two model ids written down, and the top bar still says us-east-1.


## 36. Bucket

### purpose

Create the private bucket for images and run files.

### Prompt

```
In S3, create a bucket named creative-studio-runs- plus your account id.
Region us-east-1.
Block all public access. Leave that on.
Versioning off. Encryption SSE-S3.
Do not upload an object. Do not add a bucket policy yet.
```

### Expected outcome

the bucket page shows Block all public access On.


## 37. CloudFront

### purpose

Give images a stable URL. The bucket stays private.

### Prompt

```
In CloudFront, create a distribution whose origin is the bucket
from prompt 36.
Origin access: Origin access control settings. Create a new OAC
named creative-studio-oac. Sign requests. Origin type S3.
Viewer protocol: redirect HTTP to HTTPS.
After it is created, copy the distribution domain name.
Copy the bucket policy the distribution page shows, and paste it
onto the bucket's Permissions tab.
Do not make the bucket public.
```

### Expected outcome

the distribution status becomes Enabled. The image URL shape is https://<domain>/campaigns/<run_id>/<round>-<n>.png. The raw S3 URL is not public.


## 38. Secret

### purpose

Put every setting value in one secret.

### Prompt

```
In Secrets Manager, store a secret named creative-studio/app.
Type Other. Add these keys:
APP_PASSCODE, SEARCH_API_KEY, NOTION_TOKEN, NOTION_PARENT_PAGE_ID,
TEXT_MODEL, IMAGE_MODEL, IMAGE_QUALITY, IMAGE_COUNT.
TEXT_MODEL and IMAGE_MODEL are the ids from prompt 35.
IMAGE_COUNT is 1. IMAGE_QUALITY is high.
Type the values in the console. Do not put them in git.
Do not add OPENAI_API_KEY or AGENT_TOKEN.
```

### Expected outcome

Retrieve secret value shows those eight keys. `.env` in the repo still has no secret values.


## 39. Roles

### purpose

Give each runtime its own role. The UI cannot call a specialist.

### Prompt

```
In IAM, create these roles with custom trust.
AgentCore roles trust bedrock-agentcore.amazonaws.com.
The UI role trusts tasks.apprunner.amazonaws.com.
creative-studio-ui: read the secret, read and write runs/* only.
creative-studio-director: read and write runs/* only.
creative-studio-strategist: invoke the text model if needed, and the gateway.
creative-studio-copywriter: invoke the text model only.
creative-studio-critic: invoke the text model only.
creative-studio-designer: invoke the image model, put objects on campaigns/* only.
creative-studio-pm: invoke the gateway only.
creative-studio-gateway: read the secret only.
No role gets AdministratorAccess.
Do not create the gateway yet. Leave invoke permissions for runtimes
that do not exist as a note you will edit in prompt 41.
```

### Expected outcome

eight roles exist. None of them has AdministratorAccess.


## 40. Gateway

### purpose

Move search and Notion off the specialist processes.

### Prompt

```
In the AgentCore console, region us-east-1, create a gateway
named creative-studio-gateway.
Inbound auth is IAM.
Execution role is creative-studio-gateway.
Add a REST target named tavily-search for POST https://api.tavily.com/search.
Outbound auth is SEARCH_API_KEY from the secret. Timeout 30 seconds.
Add a REST target named create-campaign-page for the Notion API,
Notion-Version 2022-06-28, outbound auth NOTION_TOKEN, timeout 30 seconds.
The page rules stay the ones in notion/server.py: Needs review,
and reuse only when the body contains this run id.
Copy the gateway URL. That is MCP_URL.
Do not create a runtime yet.
```

### Expected outcome

the gateway page lists both targets. Opening the gateway URL in a browser returns 403.


## 41. Runtimes

### purpose

Host the Director and the five specialists as separate runtimes.

### Prompt

```
Build one container per runtime from creative-studio-aws and push
each image to ECR in us-east-1.
In the AgentCore console, create six Host agent runtimes, microVMs,
platform V2, inbound auth IAM:
creative-studio-strategist, creative-studio-copywriter,
creative-studio-critic, creative-studio-designer,
creative-studio-pm, creative-studio-director.
Each uses its own role from prompt 39.
Timeout at least 300 seconds.
Environment names only: TEXT_MODEL, IMAGE_MODEL, IMAGE_COUNT,
IMAGE_QUALITY, MCP_URL, RUN_BUCKET, IMAGE_BASE_URL, AWS_REGION,
AWS_AUTH=iam.
Do not put SEARCH_API_KEY or NOTION_TOKEN on a specialist.
Write the five specialist URLs into config/agents.yaml on the
Director image only.
Then edit the Director role so it may invoke only those five
runtimes, and edit the UI role so it may invoke only the Director.
```

### Expected outcome

six runtime pages show a healthy endpoint. An unsigned POST to a specialist returns 401 or 403.


## 42. App Runner

### purpose

Serve the website and the run API. The browser talks only to this service.

### Prompt

```
Build web/out. Push a UI image that runs
uvicorn app.main:app --host 0.0.0.0 --port 8000
and does not mount /a2a or /mcp.
In App Runner, create creative-studio-ui from that image.
Port 8000. Health check GET /health.
Request timeout above 300 seconds.
Instance role creative-studio-ui.
Set RUN_BUCKET, IMAGE_BASE_URL, AWS_REGION, and PUBLIC_URL
to the service URL after the domain exists.
APP_PASSCODE is read from the secret, not pasted as a plain value
in the service page if the console lets you reference the secret.
```

### Expected outcome

GET https://<domain>/health returns {"status": "ok"} with no cookie. POST /api/runs without the cookie returns 401.


## 43. One live campaign

### purpose

Run one real brief after every check above has passed.

### Prompt

```
This step calls Bedrock, S3, Tavily, and Notion. It spends money.
Use a brief you can throw away. IMAGE_COUNT stays 1.
Open the App Runner URL, enter the passcode, and start the run.
Wait until the run has an outcome.
```

### Expected outcome

you see three captions, a CloudFront image URL, a verdict, and a Notion page whose body contains the run id. CloudWatch logs for that run do not contain the Notion token or the search key.
