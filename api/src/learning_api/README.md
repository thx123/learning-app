# learning_api/

* `main.py`: the app.
* `accounts.py`: sign-up, sign-in and who is asking.
* `courses.py`: lessons, exercises, answers, reviews and what to do next. Also lets a demo guest skip to the next review.
* `studio.py`: courses written in the app: drafts, versions, review and publishing.
* `suggestions.py`: lessons that AI drafts from a source: asking for one, and what the editor does with it.
* `drafting.py`: how a lesson is written and checked.
* `ai.py`: asks the AI, and stops at the monthly limit.
* `demo.py`: links that let people try the studio without an account, and the command that makes them.
* `samples/`: a source with prepared answers, for when there is no AI service, and the course that a guest starts with.
* `draft_worker.py`: does that work when the drafting workflow asks for it. Runs as a process of its own.
* `editors.py`: the command that says who may use the studio.
* `mastery.py`: when an exercise is due again, and how much of a lesson is mastered.
* `forward.py`: tells each learner's workflow where they stand after new answers, and each drafting workflow what the editor wants. Runs as a process of its own.
* `models.py`: the tables.
* `db.py`: the connection.
* `content/`: the courses, one folder for each and one file for each lesson.
* `sync.py`: checks those files and copies them to the database.
* `openapi.py`: prints the API's description.
