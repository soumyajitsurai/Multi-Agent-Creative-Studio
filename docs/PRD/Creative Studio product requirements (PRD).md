# Creative Studio: product requirements (PRD)

Dec 16, 2026 · @Soumyajit Surai

## Overview and goals

Creative Studio takes one campaign brief and returns a checked campaign: sourced trends, 3 captions, images, and a dated timeline on a Notion page. A person can start the run on the website or from the command line. One FastAPI app holds the Director, five specialists, the Notion tool, and the site. The specialists answer over A2A on that same app.

**Product goals for this release**

1. One brief in, one Notion page out, with no questions asked during the run.
2. The Critic scores the work, and code decides what happens next.
3. Images are made only after the captions are approved.
4. Every run ends with one named outcome. Captions and a timeline are kept when the image step fails.
5. A demo run stays small. Past runs shows an estimate from the text-token and image-token rates. Search is not included.

**The six agents**

| Agent | Its one job |
| --- | --- |
| Director | Runs the order of work, reads the Critic's verdict in code, decides what to redo, stops after 5 rounds |
| Strategist | Finds 3 to 5 sourced insights for the audience, and a tone |
| Copywriter | Writes exactly 3 captions in the brand's voice |
| Designer | Turns approved captions into images and returns their links |
| Critic | Scores captions and images against the brief. Answers `APPROVED` or `NEEDS_REVISION` |
| Project Manager | Builds the dated timeline and saves the Notion page through `create_campaign_page` |

## Users and user stories

The primary user is a small brand owner or marketer. The operator runs and maintains the app.

| ID | As a... | I want to... | So that... |
| --- | --- | --- | --- |
| US-1 | brand owner | give one short brief and get a whole campaign back | I don't spend the evening writing it by hand |
| US-2 | brand owner | see where each trend came from | I can check that the campaign is sourced |
| US-3 | brand owner | get 3 captions in my brand's voice | I can pick the one I like |
| US-4 | brand owner | get a picture that fits the captions | I can review a visual with the words |
| US-5 | brand owner | know the copy and the picture were checked against my rules | An off-brand line is sent back |
| US-6 | brand owner | see the campaign on one Notion page with dates | I can review and plan from one place |
| US-7 | brand owner | still get the captions and plan if the picture fails | One broken step does not drop the words |
| US-8 | operator | see one outcome and a run report | I can tell what happened |
| US-9 | operator | switch image making off while testing text | I don't pay for images I don't need |
| US-10 | operator | change a caption rule without touching the graph | Style lives in the skill file |
| US-11 | brand owner | open the website, enter a passcode, and watch the run | I don't need the command line |

## Functional requirements

Must means this release includes it.

### Director (FR-D)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-D1 | Takes a brief from the website or from `python -m director`. Fields: brand, product, audience, voice, banned words, launch date, image count. | Must |
| FR-D2 | Calls agents in order: Strategist, then Copywriter and Critic until the captions pass, then Designer and Critic, then Project Manager. | Must |
| FR-D3 | Reads the Critic's verdict in code. On `NEEDS_REVISION` it reruns only what `redo` names: `copy`, `image`, or `both`. | Must |
| FR-D4 | Stops after 5 rounds with `MAX_REVISIONS_REACHED` and keeps the highest-scoring version. The Project Manager runs only after a person approves a Critic verdict of `APPROVED`. | Must |
| FR-D5 | Ends a finished run with one outcome code and writes a run report: each reply, verdict, seconds, and cost. | Must |
| FR-D6 | `--skip-images` skips the Designer. | Must |
| FR-D7 | The website advances one specialist per `POST /api/runs/{id}/next` and can cancel a run. | Must |

### Strategist (FR-S)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-S1 | Returns 3 to 5 insights for the brief, each with text and a source URL, plus a tone taken from the brief's voice. | Must |
| FR-S2 | If search fails, the key is missing, or fewer than 3 results have both text and a URL, the reply is `SEARCH_UNAVAILABLE` with empty lists. The Copywriter continues from the brief. The run does not invent a trend. | Must |
| FR-S3 | Search results are findings. The Director's order is code. | Must |

### Copywriter (FR-C)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-C1 | Returns exactly 3 captions. A hashtag-only line is folded onto the caption above it. One retry if the count is still wrong. | Must |
| FR-C2 | The brief's banned words are in the prompt. | Must |
| FR-C3 | On a redo, the prompt includes the Critic's feedback. | Must |
| FR-C4 | Style rules live in `agents/copywriter/skills/instagram-copywriting/SKILL.md`. Banned words do not. | Must |

### Designer (FR-I)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-I1 | Starts only after the Critic has approved the captions, or when a later verdict asks for an image redo. | Must |
| FR-I2 | The prompt names the product, setting, and mood, and bans real faces, other brands' logos, and text in the picture. | Must |
| FR-I3 | The count comes from `IMAGE_COUNT`, which stays at 1. The form shows Images as 1 and stores `image_count` as 1. | Must |
| FR-I4 | Calls the OpenAI image API. `IMAGE_MODEL` and `IMAGE_QUALITY` are settings. | Must |
| FR-I5 | Uploads each PNG to Vercel Blob as `campaigns/<run_id>/<round>-<n>.png`, public, with overwrite. | Must |
| FR-I6 | Replies with `{url, prompt}`. Image bytes are not returned. | Must |
| FR-I7 | On failure, retries once with a safer description. If that fails, returns no images. The run stays on review as `IMAGES_MISSING`. The Project Manager is not called. | Must |
| FR-I8 | On an image redo, captions are left unchanged. | Must |

### Critic (FR-R)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-R1 | Returns one JSON object: `verdict` (`APPROVED` or `NEEDS_REVISION`), `redo` (`copy`, `image`, `both`, or `none`), scores `on_brief`, `brand_voice`, and `image_match` from 1 to 5, and `feedback` under 300 characters. `APPROVED` pairs with `none`. | Must |
| FR-R2 | Scores tone, banned words, and whether the captions are on topic. | Must |
| FR-R3 | Scores `image_match` when images are present. The prompt says to set `image_match` to 1 when there is no image. | Must |
| FR-R4 | A reply in the wrong shape is sent back once, then the run ends as `CRITIC_FORMAT_ERROR`. It is never read as approval. An approval that also asks for a rewrite is returned without that extra model call. A score of 0 is stored as 1. Feedback sent as notes is joined into one sentence. The four redo words are accepted in any case. An unparsed reply does not spend a round. | Must |

### Project Manager and Notion (FR-P)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-P1 | Builds a timeline of task, owner, and due date, working back from the launch date, then sorted earliest first: Prepare the images, Review the captions, Schedule the posts, Publish the campaign. | Must |
| FR-P2 | Creates one child page under `NOTION_PARENT_PAGE_ID` through `create_campaign_page`. The body is Needs review, Brief, Captions, Image, and Timeline. The title is the brand or product, then the local time. | Must |
| FR-P3 | If Notion fails, the reply still includes the timeline and `notion_error`, and the outcome is `NOTION_SYNC_FAILED`. | Must |
| FR-P4 | A second call reuses a page only when that page contains this `run_id`. | Must |

### Website (FR-W)

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-W1 | The first screen posts the passcode. A match sets an httpOnly cookie. `/api/runs` returns 401 without it. | Must |
| FR-W2 | The new-campaign form collects the brief. Progress shows the brief as read-only fields and the Critic's last feedback, and updates without a full reload. | Must |
| FR-W3 | Review shows the picture above the captions. Approve is offered only when the Critic accepted the work. Results show trends, captions, images, the verdict, and the Notion link. Edit and rerun fills the form. Past runs list brand, result, and an estimate. | Must |

## Non-functional requirements

| Area | Requirement |
| --- | --- |
| Speed | One specialist per request. The Vercel function allows 300 seconds. The A2A client waits up to 300 seconds. |
| Cost | The form and `IMAGE_COUNT` stay at 1. `--skip-images` skips the Designer. The stored cost is an estimate. A campaign with no measured usage stores 0, and Past runs shows a dash. |
| Reliability | A `TimeoutError` retries after 2 seconds and again after 5 seconds, then `AGENT_TIMEOUT`. Other specialist exceptions are `AGENT_ERROR`. |
| Correctness | An invalid Critic reply is never treated as approval. The cap is 5 rounds. |
| Security | `/a2a` and `/mcp` return 401 without `AGENT_TOKEN`. The app will not start when that setting is empty. `/api/runs` requires the passcode cookie. The passcode is compared in constant time and is not the agent token. Keys stay in environment settings. The live Vercel project has Deployment Protection on. |
| Privacy | The brief, captions, and image prompt go to the model provider. The finished plan goes to Notion. Search queries go to Tavily. |
| Safety | The image prompt bans real faces, other brands' logos, and text in the picture. The Notion page is created as Needs review. The app does not post to a social network. |
| Observability | The command line prints one line per step and a final line: outcome, round, seconds. The run report keeps each reply, verdict, seconds, and cost. |
| Tests | pytest from the project folder, with `OPENAI_API_KEY` unset. Tests use fakes. |

## Acceptance criteria

| ID | Given | When | Then | Covers |
| --- | --- | --- | --- | --- |
| AC-1 | A brief that bans a word | The Copywriter uses that word | The Critic can answer `NEEDS_REVISION` with `redo` `copy`, and a later approval ends `APPROVED` | FR-C2, FR-R2, FR-D3 |
| AC-2 | Approved captions | The Designer runs | An image link is returned with its prompt | FR-I1, FR-I5, FR-I6 |
| AC-3 | A verdict with `redo` `image` | The loop continues | The Designer runs again and the captions stay the same | FR-R3, FR-I8, FR-D3 |
| AC-4 | The image call fails | The Designer finishes its retry | The outcome is `IMAGES_MISSING`, the stage stays `review`, and the timeline is not requested | FR-I7 |
| AC-5 | A Critic reply that is not the verdict | The Director reads it | One retry, then `CRITIC_FORMAT_ERROR`. Never `APPROVED` | FR-R4 |
| AC-6 | A Critic that never approves | The loop runs | It stops after round 5 with `MAX_REVISIONS_REACHED` | FR-D4 |
| AC-7 | Search fails, or fewer than 3 results have a source | The Strategist runs | The reply is `SEARCH_UNAVAILABLE` and the Copywriter still runs | FR-S2 |
| AC-8 | Notion rejects the page | The Project Manager finishes | The timeline is kept and the outcome is `NOTION_SYNC_FAILED` | FR-P3 |
| AC-9 | A call to an agent or `/mcp` with no token | It arrives | The response is 401. The agent card still opens | Security |
| AC-10 | A full approved run | It finishes | One Notion page holds the brief, the captions, the images, and the timeline | FR-P2 |
| AC-11 | A visitor with no passcode | They call `/api/runs` | The response is 401. `/health` still returns `{"status": "ok"}` | FR-W1 |

## Release

The practice prompts 1 through 34 are in the app: contract, agents, loop, command line, run routes, Notion tool, passcode, website, Designer, and Strategist. The live site is `https://creative-studio-two-xi.vercel.app`.

## Out of scope

Posting to social networks, user accounts, saved brand kits, video, carousels, languages other than English, hand-editing images, and a separate service per agent.

## Still open

1. If the Critic rejects the captions on all five rounds, the Designer does not run.
2. The Designer reads `IMAGE_COUNT` from the environment. The form stores 1 and does not offer another count.
3. Whether the Critic's `image_match` score is reliable on `gpt-4o-mini` is unmeasured.
4. The under-$0.50 target has not been checked against a set of briefs. Past runs shows an estimate, not the provider's bill.

## Related documents

- `docs/BRD/Creative Studio business requirements (BRD).md`
- `docs/Creative Studio practice prompts.md`
- `docs/Architecture/Creative Studio high-level design (HLD).md`
- `docs/Creative Studio Vercel build playbook (review draft).md`
- `README.md`
- `docs/interface.md`
- `docs/issues.md`
- `docs/Testing/Creative Studio testing.md`
- `docs/UI-UX/Creative Studio wireframes.md`
