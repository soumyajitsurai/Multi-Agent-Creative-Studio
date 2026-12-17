# Creative Studio: business requirements (BRD)

Dec 16, 2026 · @Soumyajit Surai

## Summary and problem

Creative Studio turns one short campaign brief into a launch-ready social campaign: current trends for the audience, three captions, images that match them, and a dated launch timeline saved to a Notion page. A team of specialist AI agents does the work. A Critic agent checks it against the brand's rules, and a person approves it before the Notion page is created.

The problem: a small brand, such as a local coffee shop or a one-person online store, needs a steady stream of social posts but has no marketing team. Getting one campaign out means researching what the audience cares about, writing copy, finding or making a picture, checking it all fits the brand, and planning when it goes out. Done by hand, that is days of hand-offs between people, or one tired owner doing it badly at night. Hiring an agency costs far more than one post is worth.

Creative Studio does those hand-offs in minutes. Think of it as a small agency in a box: a researcher, a copywriter, a designer, an editor with a red pen, and a project manager, each doing one job and passing the work along. The editor (the Critic) can send work back, up to five rounds, so what comes out has already been checked.

This BRD describes the built app: one program that runs on a laptop and as one Vercel project. A person starts a run on the website or from the command line. The high-level design covers how the parts fit together.

## Business goals and success measures

Creative Studio succeeds when a brand owner gets a campaign they would actually post, quickly and cheaply, and never gets one that breaks their own rules. The targets below are for a test set of about 12 briefs; they are goals to measure against, not measured results yet.

| Goal | Measure | Target |
| --- | --- | --- |
| Save time | Time from brief to finished campaign page | Under 3 minutes for a run approved on round 2. Each specialist call may take up to 300 seconds, so this remains a goal |
| Stay on brand | Captions that use a word the brief bans | Zero reach the final page. The Critic is asked to catch them. On the website, Approve also scans the captions and refuses a banned word |
| Images that fit | The Critic's image\_match score (1 to 5) on approved runs | 4 or higher on average |
| Get it right early | Runs approved on round 1 or 2 | At least 70% |
| Never fake a pass | Runs marked APPROVED when the Critic's reply was invalid | Zero, enforced by tests |
| Real research | Trends that come with a working source link | Every trend; none made up when search fails |
| Ready to act on | Runs that finish through the Project Manager and land on a Notion page with captions and a timeline | Images are on that page when the Designer ran |
| Stay cheap | Cost of one full run at the default of one image | Under $0.50. Past runs shows an estimate. That target has not been measured against a set of briefs |
| Fail clearly | Runs that end with a named outcome instead of hanging | 100% |

In a real business, two numbers would follow from these: how many hours a week the owner gets back, and how many campaigns go out per month. Neither can be measured in a test build without real customers.

## Users and stakeholders

One kind of person asks for a campaign; a few others care about what comes out. In the test build, Soumya plays every role.

| Who | What they want from Creative Studio | How they touch it |
| --- | --- | --- |
| Brand owner or marketer (primary user) | A campaign they can post this week, in their brand's voice, without writing or designing it themselves | Enters the passcode, writes the brief, watches the run, reads the Notion page, and posts what they like |
| The brand's audience | Posts that feel relevant and honest | Never touches it directly; sees only what the owner posts |
| Reviewer of the plan (owner, partner or client) | One page with everything in it, already checked | Opens the Notion page; approves or asks for changes |
| Builder and operator (Soumya) | A system that is easy to run, cheap, and shows real multi-agent engineering | Builds, deploys, runs tests and reads the run reports |
| Course grader | A working multi-agent demo | Not this release. This repo is the Vercel app |
| Hiring manager or engineer (Vercel build) | Evidence of distributed agent design, a quality gate and real deployment | Reads the public repo and README; watches the demo video |

## Scope

The first release handles one brief per run, from start to a finished Notion page. A person starts it on the website or from the command line. Everything else is left out so the effort goes into making that one path correct and well checked.

**In scope**

- One campaign brief per run: product, audience, tone, words to avoid, launch date.
- Research: 3 to 5 current trends for the audience, each with a source link. Fewer than 3 sourced results counts as a failed search.
- Copy: exactly 3 social captions in the brand's voice.
- Images: made after the captions pass. The form offers one image, and that is the number stored with the brief. Generation follows the `IMAGE_COUNT` setting, which stays at 1.
- Review: a Critic that scores copy and images and can send either back, up to 5 rounds.
- Plan: a dated launch timeline, saved with everything else to one Notion page marked Needs review.
- A passcode-gated website: brief, progress, review, results, and past runs.
- A run report for every run, with each agent's reply, each verdict, the time taken, and an estimated cost. Past runs shows that total. Search is not included, and a campaign saved before the estimate shows a dash.
- Named outcomes for every failure, so a run never hangs or pretends to succeed.

**Out of scope for the first release**

- A mobile app.
- Posting to Instagram or any other social network; the owner posts by hand.
- User accounts, several brands at once, or saved brand profiles between runs.
- Video, carousels, ads or paid promotion.
- Copy in languages other than English.
- Editing an image by hand inside the product.

**Later, if there's time**

- A saved brand kit (logo, colours, banned words) so the brief can be shorter.
- Scheduling posts through a social media tool.

## Business requirements

Each requirement says what the business needs, not how it's built. The PRD turns each one into features and acceptance tests.

| ID | Requirement | Why it matters |
| --- | --- | --- |
| BR-1 | The owner can get a full campaign from one short brief. The specialists do not stop to ask questions. The owner approves once before the Notion page is created. | The point is to save the owner's time, so the product can't keep asking questions. |
| BR-2 | Every trend the campaign rests on comes with a real source, and nothing is invented when research fails. | A campaign built on a made-up trend embarrasses the brand. |
| BR-3 | The campaign always includes exactly 3 captions in the brand's voice, with none of the brief's banned words. | Three gives the owner a choice without overwhelming them; banned words are a hard brand rule. |
| BR-4 | The campaign includes images that match the approved captions (UC-IMG below). | A social post without a picture gets far less attention, and most small brands can't make one quickly. |
| BR-5 | Every campaign is checked by an independent reviewer before it's shown, and sent back when it falls short, at most 5 rounds. | Catches mistakes before the owner sees them, without looping forever. |
| BR-6 | The finished campaign lands on one shareable page with captions, images and a dated timeline. | The owner, or whoever approves posts, needs everything in one place. |
| BR-7 | Every run ends with a clear result that says what happened, including partial results when one step fails. | The owner must never be told a campaign is ready when it isn't. |
| BR-8 | A run costs under $0.50 and finishes in a few minutes. | It has to be cheaper and faster than doing it by hand. |
| BR-9 | Keys and passwords never appear in code, logs or shared pages, and only the system's own parts can call each other. | A leaked key costs money and trust. |

### Image generation use case (UC-IMG)

**In plain words:** once the words are approved, Creative Studio makes the picture to go with them, checks the picture actually fits, and puts it on the campaign page. The owner gets a post-ready image without a designer, a stock photo search or a second tool.

|  |  |
| --- | --- |
| **Who benefits** | The brand owner, who would otherwise post text only, reuse an old photo, or pay for design |
| **Starts when** | The Critic has approved the captions for this round |
| **Gives back** | One image by default, each with a lasting public link and the description used to make it, scored for fit |
| **Done by** | The Designer agent makes the images; the Critic judges them; the Project Manager puts them on the Notion page |

**Main flow**

1. The Designer reads the brief and the approved captions and writes a picture description that names the product, the setting, and the mood.
2. It sends that description to the OpenAI image API. The model, quality, and count are settings. The running count is 1.
3. It saves each image to Vercel Blob and passes on only the public link, never the picture itself.
4. The Critic looks at each image next to the captions and the brief, and gives an image\_match score from 1 to 5.
5. If the image fits, the run moves on, and the Project Manager adds the image links to the Notion page with the captions and timeline.

**When it doesn't go to plan**

- **The image doesn't fit the captions.** The Critic asks for an image redo, and only the Designer runs again, with the Critic's feedback. The captions stay as approved. This counts toward the 5-round limit.
- **The image model refuses or is busy.** The Designer tries once more with a safer description. If that still fails, the run keeps the captions, stays on the review screen, and ends as IMAGES\_MISSING. The Project Manager is not called.
- **The captions never pass.** If the Critic rejects the captions on all five rounds, the Designer does not run. The Project Manager is not called. The outcome is MAX\_REVISIONS\_REACHED.
- **The description asks for something the product will not draw.** The prompt bans real faces, other brands' logos, and text in the picture.

**Business rules for images**

- Images are made fresh for each campaign; the product does not copy or edit someone else's picture.
- The description asks for no real people's faces, no other brands' logos, and no text in the picture.
- An image reaches the Notion page only after the Critic has scored it.
- The image links are public Blob URLs, so the page still shows the picture after the run.
- The image call is the largest part of a run's cost. Tests and the command line can switch image making off. Past runs shows the campaign total as an estimate. Search is not included.

## Assumptions, constraints and risks

**Assumptions**

1. A short written brief is enough to describe what a small brand wants from one campaign.
2. gpt-4o-mini can write good captions and can judge an image well enough to score it. Whether the image score is reliable is unmeasured.
3. The OpenAI image API is available. The model id is a setting. The form and the running count are both 1.
4. Tavily returns current enough trends for the audience. A search that yields fewer than 3 sourced results is treated as unavailable.
5. One Notion page per campaign, marked Needs review, is a format the owner is happy to work from.

**Constraints**

- **Time:** built in about a week of evenings, around a full-time job.
- **Model:** gpt-4o-mini for all text. Images use the OpenAI image API. Python 3.12.
- **Cost:** a run under $0.50 is the goal. The saved cost is an estimate from the text-token and image-token rates. The same total is one row in `campaign_cost`.
- **Hosting:** one FastAPI app, on a laptop or as one Vercel project. The live site is `https://creative-studio-two-xi.vercel.app`.
- **No posting:** the product never publishes to a social network on its own. The Notion page opens as Needs review.

**Risks and mitigations**, most serious first

| Risk | Effect | Mitigation |
| --- | --- | --- |
| A campaign breaks the brand's own rules (banned word, wrong tone) | Owner loses trust; post may embarrass the brand | The brief's banned words are in the Critic's prompt. Code reads the verdict and never guesses approval |
| An invalid Critic reply is read as approval | Bad work reaches the page marked as checked | Strict verdict format; one retry, then CRITIC\_FORMAT\_ERROR; that reply does not spend a round |
| An image doesn't match the copy, or is unsafe | Confusing or harmful post | image\_match score with an image-only redo; the prompt bans real faces, other brands' logos, and text; one safer retry; images reach the page only after scoring |
| Made-up trends | Campaign rests on something false | Each trend needs a source link. Fewer than 3, or a failed search, returns SEARCH\_UNAVAILABLE and empty lists |
| A key leaks | Someone runs up a bill | Keys only in environment settings. The website passcode and the agent token are separate. Agent and Notion calls need the token |
| One agent is slow or down | Run hangs | Each call may take up to 300 seconds, then retries after 2 seconds and 5 seconds. A named outcome stops the run. Captions and a timeline are still requested when only the image step fails |
| Image costs creep up | Over budget | The default image count is 1. Image making can be switched off |
| Five caption rejections skip the picture | The owner gets the best captions and the Critic's review, and no image | The Project Manager does not run. The outcome is MAX\_REVISIONS\_REACHED |
| A run on Vercel moves to a new instance | A later step cannot find the saved run | When `DATABASE_URL` is set, the campaign is a Postgres row, so a new server reads the same campaign. Images stay in Blob and the page stays in Notion |

## Related documents

- `docs/PRD/Creative Studio product requirements (PRD).md`
- `docs/Architecture/Creative Studio high-level design (HLD).md`
- `docs/Creative Studio practice prompts.md`
- `docs/Creative Studio Vercel build playbook (review draft).md`
- `README.md`
- `docs/Testing/Creative Studio testing.md`
- `docs/UI-UX/Creative Studio wireframes.md`
