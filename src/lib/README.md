# src/lib/

* `exercise.ts`: the shape of an exercise, and links into Python Lab. Safe to use in the browser.
* `lab.ts`: reads Python Lab's content for the home page. Server only, because it loads every topic.
* `lab.test.ts`: tests for both.
* `api.ts`: calls the API as the person who is signed in. Server only.
* `api-types.ts`: the API's types. Made by `make types`; never edit it.
* `courses.ts`: reads courses and lessons. Server only.
* `studio.ts`: reads drafts and versions, for editors. Server only.
* `draft.ts`: changes to a course while it is being written.
* `review.ts`: what the next step is for a course, and what a version that was sent back leads to.
* `format.ts`: what the buttons above a lesson's text do to its Markdown.
* `when.ts`: says how far off a time is, such as "in 3 days".
* `paths.ts`: addresses of pages, and which ones are safe to go to after signing in.
