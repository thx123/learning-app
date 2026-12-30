# src/app/

* `layout.tsx`: the HTML around every page.
* `page.tsx`: the home page, a choice between the parts of the app. It is drawn on the server, and offers the studio if there is a demo link in `DEMO_LINK`. `page.test.tsx` draws it with and without one.
* `first-exercise.tsx`: the Python question at the end of the home page. It runs in the browser.
* `inline-code.tsx`: draws text between backticks as code.
* `courses/`: a course's lessons and what to do next, and a lesson with its exercises. `quiz.tsx`, one question, and `questions.tsx`, all questions of a lesson, run in the browser.
* `studio/`: where editors write a course and review its versions. `[course]/` has the lessons and what learners don't see yet, and `[course]/lessons/` has each lesson with a preview. `use-draft.ts` saves both. `[course]/ai/` has AI draft a lesson from a source. `actions.ts` there saves, sends and publishes. `workflow-link.tsx` leads to a workflow in Temporal.
* `try/[code]/`: where a demo link leads. Opening it changes nothing; the button starts a space for the guest.
* `site-nav.tsx`: the links at the top of those pages.
* `day.tsx`: writes a date.
* `no-accounts.tsx`: shown instead of the sign-in and sign-up forms in a copy that only has demo links.
* `sign-in/`, `sign-up/`: both use `account-form.tsx`.
* `actions.ts`: what forms ask the web server to do: sign in or out, and check an answer.
* `error.tsx`: shown when a page can't load, such as when the API is down.
* `not-found.tsx`: shown for an address that leads nowhere.
* `globals.css`: all styles, in the same colors as Python Lab.
