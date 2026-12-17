# Creative Studio: wireframes

Dec 16, 2026 · @Soumyajit Surai

These are the screens in `web/app/page.tsx`. One page holds all of them. The page background is soft gray. Cards are white. Type is charcoal. Buttons and the wordmark accent are plum.

Colors are in `docs/interface.md`.

## Shared chrome

Every screen uses the same top bar. The content width is 1080 pixels. Below 800 pixels the two-column workspace stacks, brief on top, and the step track scrolls sideways.

![Top bar. A plum circle with a white C, then Creative Studio, and a Locked pill.](wireframe-chrome.png)

The wordmark is a plum circle with a white C, then "Creative" in charcoal and "Studio" in plum.

The status pill is one of:

| Screen | Pill | Dot |
| --- | --- | --- |
| Passcode | Locked | Gray |
| New campaign | Ready | Plum |
| Progress | Running | Plum |
| Review | Review | Plum |
| Results | The outcome, or Done | Plum only when the outcome is APPROVED |
| Past runs | Archive | Gray |

Progress has a Cancel button. It posts to `POST /api/runs/{id}/cancel`. The step already running finishes, then the page opens Results and the line says cancelled.

## 1. Passcode

A centered card, about 420 pixels wide. The pill says Locked.

![Passcode screen. A centered card asks for the passcode, shows that the passcode was refused, and has a Continue button.](wireframe-passcode.png)

The field is a password input and is required. A mismatch shows "That passcode was refused." and stays on this card. A match opens New campaign.

## 2. New campaign

A title, then a two-column card. The left column is about 360 pixels. The right column is empty until a run finishes.

![New campaign screen. The brief form is on the left and an empty campaign panel is on the right.](wireframe-campaign.png)

Audience is a text area. Images is a read-only 1. Banned words are one field, separated by commas. Start posts the brief and opens Progress. If the run cannot be created, the page stays here and shows "The run could not start." Past runs opens the archive.

## 3. Progress

The title shows the round. A step track sits under it. The brief is read-only, in one row on a wide screen and stacked on a narrow one. The Critic note is below the brief.

![Progress screen for round 2. Strategist and Copywriter are done, Designer is working, and Critic and Project Manager are waiting.](wireframe-progress.png)

The five steps are Strategist, Copywriter, Designer, Critic, and Project Manager. A step is waiting, working, or done.

| State | Mark | Label |
| --- | --- | --- |
| Waiting | Pale role icon | Gray |
| Working | Plum role icon, with a ring | Charcoal |
| Done | Plum circle, white role icon | Plum |

The icons are a compass for the Strategist, a pen for the Copywriter, a picture for the Designer, a star for the Critic, and a clipboard for the Project Manager.

On this screen the working step is the one the page is calling. Finished steps stay filled. Cancel sits under the Critic note. The pill changes to Cancelling, and the button says Cancelling until the current step returns. When the Critic accepts the work, or the five rounds are used up, or the image is missing, the page moves to Review. After a person approves, or after cancel, the page moves to Results. If a step fails, the page stays here and shows "The run could not continue." If cancel itself fails, the page says "The run could not be cancelled." and the run continues.

## 4. Review

![Review screen for Harbor Coffee. Scores, the image, one caption, Approve, and a note.](wireframe-review.png)

The pill says Review. The title is the brand. The picture sits above the captions. Scores show when the verdict has them. A collapsed Agents list opens each role.

Approve is a plum button, and it is shown only when the Critic accepted the work with no rewrite, the image step succeeded or was skipped, the campaign is still active, and no caption contains a banned word. The line under the title says to approve it to create the Notion page. When Approve is hidden, that line is the Critic's note, or the outcome.

A note field and Send to copywriter sit under the captions while the round is still under 5. Send to designer is there too, unless the brief skipped images. Both stay disabled until the note has text. At round 5 those controls are hidden. Edit and rerun and Cancel stay.

## 5. Results

The title is the brand, or the product, or "Untitled". The line under it is the verdict, or the outcome, or "None yet." Every step on the track is done. The card splits again: notes on the left, the campaign on the right.

![Results screen for Harbor Coffee. Locked brief and scores on the left. Image, captions, and trends on the right.](wireframe-results.png)

The brief fields are read-only. Scores show only when the verdict has them. Open in Notion is a link when `notion_page_url` is set, and a disabled button when it is not. Edit and rerun fills the new-campaign form with this brief. Past runs opens the archive.

Empty pieces say "None yet." That covers a missing image, missing trends, and missing Critic feedback. Each caption has Copy, which changes to Copied. If the copy fails, the page says "The caption could not be copied."

On a narrow screen the brief and verdict sit above the image, captions, and trends.

## 6. Past runs

A centered card, wider than the passcode card, about 720 pixels. The pill says Archive.

![Past runs screen. A centered card lists Harbor Coffee, Northwind Tea, and Rivermark Cola.](wireframe-archive.png)

The list has three headings: Brand, Result, and Estimate. Each row is the brand, the outcome, and the estimate. A row with no outcome shows a dash. A total above zero shows as dollars and the word estimate, such as `$0.04 est.`. A missing or zero total shows a dash. Choosing a row opens that run on Review when it is still waiting, and on Results otherwise. New campaign clears the form and opens the brief. An empty archive says "No runs yet." A failed load says "The runs could not be loaded."

## How the screens connect

![Screen flow. Passcode continues to New campaign, which starts Progress, which stops on Review. Approve opens Results. Past runs opens from New campaign, Review, and Results. Edit and rerun returns to New campaign.](wireframe-flow.png)

A refused passcode stays on Passcode. A run that cannot start stays on New campaign. A run that cannot continue stays on Progress. A campaign the Critic has accepted stops on Review until the person approves, sends it back, or cancels.

## Related documents

- `docs/interface.md`
- `docs/PRD/Creative Studio product requirements (PRD).md`
- `docs/Architecture/Creative Studio high-level design (HLD).md`
