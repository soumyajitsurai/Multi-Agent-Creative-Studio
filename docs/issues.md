# Issues and fixes

Creative Studio, December 15, 2026. These are the failures found while running Harbor Coffee, Northwind Tea, and Rivermark Cola.

21 fixed. 1 still open.

## Fixes applied

| # | Issue | What broke | Fix |
| --- | --- | --- | --- |
| 1 | Results page crashed | Insights arrived as objects with text and a URL. React tried to render the object and showed “Application error”. | Each insight is rendered as text, and as a link when a URL is present. |
| 2 | Designer never ran | The director waited 5 seconds. The critic took about 18 seconds, so the step was saved as an agent error and the image step was skipped. | The director now waits up to 300 seconds, matching the app limit. |
| 3 | Captions were rejected | The model returned three captions as six lines: a sentence, then a hashtag-only line. The app required exactly three lines. | A hashtag-only line is folded onto the caption above it. If the count is still wrong, the copywriter retries once. |
| 4 | Image was on the page but not visible | The picture sat under the trends, the captions, and a long generation prompt, below the fold. | Images sit directly under the title. The generation prompt is no longer shown. |
| 5 | Notion page was not created | The project manager posted to /mcp, which rejects POST. The Notion server was also not started with the app, and its reply was not read as a page URL. | Calls go to /mcp/. The app starts the Notion server on startup and reads the page URL from the tool result. |
| 6 | Wrong Notion page was linked | Search returned the first page it found. A run was attached to an old “Example task” page. | An existing page is reused only when its body contains this run’s id. |
| 7 | Notion page was one flat dump | The brief was raw JSON, and captions, the image, and the dates were loose paragraphs. | The page is split into Needs review, Brief, Captions, Image, and Timeline. |
| 8 | Campaign pages shared one title | Every Harbor Coffee page was named only “Harbor Coffee”, so the parent list could not tell them apart. | The title is the brand, then the generation time, as in “Northwind Tea — 2026-12-15 23:14”. |
| 9 | Timeline was newest first | Publish (launch day) was listed first and Prepare the images was last. | Steps are numbered from the earliest date: prepare images, review captions, schedule posts, publish. |
| 10 | An unparsed critic reply spent a revision | Invalid JSON and an approval that also asked for a rewrite shared one sentence. Each one counted as a revision, so Harbor Coffee at 23:11 ended with no image. | Those replies do not spend a round. Invalid JSON says “The critic reply is not valid JSON.” An approval that also asks for a rewrite says that. |
| 11 | Critic scores and feedback failed validation | Rivermark Cola sent an image score of 0 and feedback as separate notes. The page showed a raw validation error. | A score of 0 is stored as 1. The notes are joined into one sentence. A score outside 1 to 5 says “Scores must be whole numbers from 1 to 5.” |
| 12 | Critic skipped a rewrite without approving | The page said “none is allowed only with APPROVED”. | The page says “The critic skipped a rewrite without approving the work.” The prompt now pairs APPROVED with redo none, and NEEDS_REVISION with copy, image, or both. |
| 13 | Image review used an unknown redo | Rivermark Cola created the image, then the critic sent a redo other than copy, image, both, or none. The run ended as CRITIC_FORMAT_ERROR and no Notion page was created. | The prompt tells the model that redo must be exactly copy, image, both, or none. Those four words are accepted in any case. |
| 14 | Deployed page returned 404 | Every request was rewritten to /api/index. The app serves the site at /, so the preview showed 404. | Requests go straight to the FastAPI app in app/main.py, which serves the site. |
| 15 | Production page returned 500 | creative-studio-two-xi.vercel.app started without AGENT_TOKEN, so the function exited on startup. | The production environment has the runtime settings, and that address now serves the fixed app. |
| 16 | Production run ended as AGENT_ERROR | The director called the unique deployment host. Deployment Protection answered 302 before the Strategist ran. | Production calls use the public domain from `VERCEL_PROJECT_PRODUCTION_URL`. |
| 17 | A live specialist timeout became AGENT_ERROR | The director retried only the builtin TimeoutError. httpx raises ReadTimeout, which is a different type, so the 2 second and 5 second retries never ran. | An httpx timeout takes those same retries, then the run ends as AGENT_TIMEOUT. |
| 18 | Critic feedback and comments showed the same note under one role | Each critic round is one note. The page printed it twice, and both rounds of an image review were filed only under Designer. | The note lives once under Critic inside a collapsed Agents list. That list also opens Strategist, Copywriter, Designer, and Project Manager. |
| 19 | Start said the run could not start | The live Blob store is public-only. Saving the campaign as a private file returned 400, so the form stayed on Start. | The campaign file is written on the server again, and pictures are public links. |
| 20 | Past runs showed 0 for every campaign | The report had a cost field. The specialists did not fill it, so the number looked like the work was free. | Each writing reply and each picture adds an estimate. Past runs shows that total as dollars and the word estimate. A campaign saved before this change shows a dash. Search is not included. |
| 21 | Live page had no styles | Every deploy stamps the same file date, October 20, 2018. The browser treated the new page as unchanged, kept the old page, and the old stylesheet was gone. | The page no longer answers “not modified” from that frozen date. A reload gets the current page and its stylesheet. |

## Still open

**Five revisions can skip the image.** The shared cap is 5. If the critic rejects the captions on all five rounds, the designer does not run. Harbor Coffee at 23:11 hit the old cap of 3.
