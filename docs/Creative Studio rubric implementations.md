# Creative Studio: rubric and implementations

Dec 16, 2026 · @Soumyajit Surai

This note is for a business or leadership reader. It walks through a 100-point review of Creative Studio and, under each point, says what the product already does.

Creative Studio is a small campaign desk in one website. A brand owner enters a brief: the brand, the product, who it is for, the voice, words that must not appear, and the launch date. Five specialists then do the work in order:

1. **Researcher (Strategist)** finds a few current trends and attaches a source link to each one.
2. **Copywriter** writes three social captions in that voice.
3. **Editor (Critic)** scores the work and can send captions or the image back for another try.
4. **Designer** makes one image after the captions are acceptable.
5. **Project Manager** writes a dated launch plan and saves the whole campaign to a Notion page marked Needs review.

A person still has to approve the campaign before that Notion page is created. The app never posts to Instagram or any other network. The owner posts by hand.

The live site is https://creative-studio-two-xi.vercel.app.

The last full score is 87 out of 100. The campaign record is one Postgres row on the Neon database attached to the Vercel project, so a new server can continue the run. A person can send the same campaign back with a note, preview and production use the public site address, a secret scan was run, and the form offers one image.

## Architecture and orchestration · 20

This point asks whether the work has a clear owner, a fixed order, and a record that survives from one step to the next. A campaign should not depend on five tools talking to each other on their own.

**One desk, one owner.** The website, the campaign record, the five specialists, and the Notion save all live in one application. A part called the Director decides who works next. The specialists do not hand work to each other. A trend found on the web cannot jump the queue or pick the next person.

**A campaign moves one step at a time.** On the website, each click forward runs one specialist, then saves. That is what lets a person watch progress, cancel, or come back. Starting a campaign from the command line uses the same order.

**The path is fixed.** Research, then captions, then the editor, then the image when images are on, then a pause for a person, then the project manager. The project manager runs only after a person approves.

**Five tries, then stop.** The editor can send work back, up to five rounds. After that the app keeps the strongest version and stops. It does not keep spending on another rewrite.

**An approval has to be a real approval.** The app accepts "approved" only when the editor is finished with both the captions and the image (or the brief asked for no image), and only when the editor is not also asking for a rewrite. A muddled reply is not treated as a pass.

**The campaign record is one database row.** When a database connection is configured, each campaign is stored as the run id, the time it was last saved, and the campaign document. The estimate is a second row, in `campaign_cost`, with the same run id. A new server reads that same campaign. When no connection is configured, the laptop keeps a file in a local folder, and a host without the database keeps a file on that server. The picture stays a public link inside the document. The Blob store rejects a private upload.

**One image, stated once.** The form shows Images as 1, and that is the number stored with the brief. The owner is not offered two or three pictures that the designer would ignore.

## Grounding and correctness · 20

This point asks whether the campaign is tied to the brief and to real sources, and whether a banned word can slip through into the final captions.

**Trends come with a source.** The researcher returns at most five trends. Each one has a sentence and a link. If search fails, the campaign continues from the brief alone, and the record says search was unavailable. The copywriter does not invent trends to fill the gap.

**Captions are a fixed set of three.** The copywriter must return exactly three captions. If the model splits a caption and its hashtags onto two lines, those lines are joined. If the count is still wrong, it gets one more try.

**Banned words are the brand's words.** They come from the brief for that campaign, not from a fixed list inside the product. When a person presses Approve, the app checks the three captions for those words as whole words, ignoring capitals. "Cheap" matches "cheap". It does not match "cheapest". If a caption contains a banned word, Approve is refused and the Notion page is not created. The editor's earlier opinion is left as it was, so the record shows both the editor's pass and the blocked word.

**Scores stay on a 1 to 5 scale.** The editor scores how well the work fits the brief, the brand voice, and the image. A zero is stored as 1. The written note is one sentence, so the review screen stays readable.

**The picture is constrained.** The request to the image maker names the product, the setting, and the mood. It also tells the maker to leave out real faces, other brands' logos, and text inside the picture.

**The Notion page is a campaign a person can act on.** It opens with Needs review, then the brief, the captions, the image, and a timeline. The timeline runs from the earliest date to launch day, and every date is on or before the launch date. Saving the same campaign again updates that campaign's page. It does not attach the work to some older page that happens to share the brand name.

## Tools, integrations, and data safety · 20

This point asks whether outside services are used on purpose, whether secrets stay secret, and whether a visitor can reach another brand's campaign.

**The website asks for a passcode.** Every campaign action checks that passcode. A match is stored in a cookie the page's scripts cannot read. A mismatch does not open the studio.

**The specialists and Notion check a separate key.** Calls between the Director and the specialists, and the call that writes the Notion page, must carry a staff key. If that key is missing, the application refuses to start, so a half-configured site does not silently accept work.

**Secrets stay off the page and out of the project files that would be shared.** The browser never receives the model key, the search key, or the Notion key. Those values live in a local settings file that is excluded from the project, and in the host's private settings for the live site. A scan of the project files found no pasted keys. The settings file with the real values was not part of that scan, because it is excluded on purpose.

**Notion is a draft, not a post.** The only Notion action is "create the campaign page." The page is filed under a chosen parent page and opens as Needs review. Nothing is sent to Instagram or any other network.

**Pictures are files, not pasted into the page.** Each image is stored under that campaign's id. A retry replaces the same file, so a failed first try does not leave a second public name behind.

**Research cannot steer the campaign.** A page found by search is a finding for the copywriter. It cannot tell the Director to skip the editor or to call a different specialist.

## Human-in-the-loop / quality gate · 10

This point asks whether a person can stop a campaign before it becomes a Notion page, and whether a weak or rule-breaking result can be waved through.

**The editor reviews first. A person reviews second.** When the editor is satisfied, the website stops on a review screen. The picture is on that screen, above the captions. The project manager has not run yet, and there is no Notion page yet.

**Approve is a narrow door.** It works only when the campaign is still active, it is waiting on that review screen, the editor approved with no rewrite requested, the image step succeeded or was skipped on purpose, and no caption contains a banned word. A cancelled campaign, a campaign that used up its five rounds, and a campaign whose image failed are not approved onto a Notion page.

**Sending back uses the same campaign.** On the review screen the person writes a note and chooses Send to copywriter or Send to designer. The note is what that specialist sees next. The round count goes up by one. The sixth round is refused, so a long argument cannot run past the cap. If the brief skipped images, Send to designer is not offered. Choosing Edit and rerun starts a fresh campaign from the brief, which is the path for a new product or a new audience.

**Cancel sticks.** Cancel marks the campaign cancelled. If the person cancels while a specialist is still working, that result is kept as cancelled, and the next step does not continue the work.

**The review screen shows the whole desk.** A collapsed list named Agents opens the researcher, the copywriter, the designer, the editor, and the project manager. The editor's notes sit once, under the editor, in round order, with a label for which roles that note covers. The person can see who said what before they approve or send the work back.

## Robustness · 10

This point asks what happens when a specialist is slow, replies in the wrong shape, or the site wakes up on a new server. A campaign should end with a clear status, not spin forever or pretend it succeeded.

**Waiting has a limit.** Each specialist call may take up to five minutes, which is the same limit the site itself allows. A slow editor no longer gets cut off at a few seconds and skipped.

**A timeout is tried twice, then named.** If a specialist does not answer in time, the Director waits 2 seconds and tries again, then waits 5 seconds and tries once more. After that the campaign ends as a timeout. The same path covers the timeout raised by the web client, which an earlier version treated as a generic crash and never retried.

**Other failures have names too.** A crash is an agent error. A reply that is not the expected shape is a bad reply. An editor reply that is still invalid after one retry is a format error, and that retry does not use up one of the five rounds. An approval that also asks for a rewrite is sent back at once, because those two instructions contradict each other.

**A failed image does not wipe the captions.** The designer gets one safer retry. If that also fails, the captions stay, the campaign stays on the review screen, and the status says the images are missing. The project manager is not called, so a campaign page is not created with a hole where the picture should be.

**A failed Notion save keeps the plan.** If Notion rejects the write, the dated timeline is still in the campaign record, and the status says the Notion sync failed.

**Five rounds is a hard stop.** If round 5 ends without an approval, the campaign keeps the highest-scoring version and stops. The project manager is not called.

**The live site calls itself at the public address.** Preview and production both use https://creative-studio-two-xi.vercel.app when the configured address is empty or still points at a laptop. That avoids a private preview link that answers with a sign-in page before the researcher can run.

**A new server can continue the campaign when the database is configured.** The next step reads the same row. The run does not vanish when the site starts a fresh copy of itself. Without that connection, the file stays on the server that wrote it.

## Testing and evaluation · 10

This point asks whether the rules above are checked on purpose, and whether anyone has watched a real campaign go through.

**Automated checks use stand-ins, so they do not spend money.** The last full run was 93 checks, all passing. Stand-ins stand in for the writing model, web search, the image maker, file storage, Notion, and the specialist calls. The checks confirm the review pause, the banned-word block, the timeout retry, the one-image brief, send-back, the refusal of a sixth round, a campaign row kept off the server disk, and the public address used by a preview.

**Three real campaigns were run by hand** on December 15, 2026: Harbor Coffee, Northwind Tea, and Rivermark Cola. Those used the real writing model, search, image maker, file storage, and Notion. Breaks found in those runs, and the fixes, are listed in `docs/issues.md`.

**The review screen was clicked through in a browser.** Images shows as a read-only 1. Send to copywriter and Send to designer stay disabled until the note has text, then they turn on.

## Code, docs, and demo · 10

This point asks whether someone outside the build can see how the product is supposed to work, and whether a live demo exists.

**The written record sits with the project.** The business requirements, the product requirements, the design, the test notes, the screen notes, and the issue list are in `docs/`. This file is the map from the review score to what was built.

**The secret scan was actually run.** Project files that would be shared were checked for pasted keys. None were found. The real settings file stays excluded.

**The demo is the live site.** https://creative-studio-two-xi.vercel.app serves this version: one image, the review pause, send-back with a note, and the Agents list.

## Still open

These are the gaps a leadership reader should still expect. They are not covered by the lists above.

**The campaign total is an estimate.** Past runs shows it as dollars with the word estimate, and the same total is one row in `campaign_cost`. Writing is priced from the amount of text. The picture is priced from the picture call. Search is not included. A campaign saved before this change shows a dash. The estimate is not the provider’s bill, and the 20 briefs have not been checked against the under-$0.50 target.

**Images are reachable by their link.** The picture file is stored at an address anyone with the link can open. The Blob store rejects a private upload, so Start fails if the app asks for one.

**The command-line path skips the person.** Starting a campaign with `python -m director` accepts a clean editor verdict on its own and does not run the banned-word check. The website is the path that pauses.

**Five rejected caption rounds never reach the designer.** The five-round cap is shared. If every round is spent rewriting captions, no image is made.

**The business targets are not measured yet.** The checks above prove the rules. They do not yet score a set of campaigns against these goals: a round-2 approval finishes in under 3 minutes, a banned word never reaches the final page, approved images average 4 or higher, at least 70% of runs are approved by round 2, and one run costs under $0.50.
