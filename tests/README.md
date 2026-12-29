# tests/

These run in Chrome, Firefox, Safari's engine and at phone size, and also check accessibility.

* `app.spec.ts` follows a guest from the home page into Python Lab. Any script error or missing file fails a test.
* `courses.spec.ts` follows a learner through a lesson, an account, the exercises and the reviews. It starts its own copy of the API, with the database `learning_app_browser`.
* `studio.spec.ts` writes a course, reviews it, publishes it and answers it.
* `next-step.spec.ts` checks what the page of a course in the studio suggests, in every state it can be in.
* `drafting.spec.ts` has AI draft a lesson, with prepared answers, and chooses what goes into the course.
* `demo.spec.ts` opens a demo link, tries the studio as a guest, and checks that nobody else sees it.
* `helpers.ts`: what these tests share.

Unit tests are beside the code in `src/lib/`.
