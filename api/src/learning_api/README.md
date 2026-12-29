# learning_api/

* `main.py`: the app.
* `accounts.py`: sign-up, sign-in and who is asking.
* `courses.py`: lessons, exercises, answers, reviews and what to do next.
* `studio.py`: courses written in the app: drafts, versions, review and publishing.
* `editors.py`: the command that says who may use the studio.
* `mastery.py`: when an exercise is due again, and how much of a lesson is mastered.
* `forward.py`: tells each learner's workflow where they stand after new answers. Runs as a process of its own.
* `models.py`: the tables.
* `db.py`: the connection.
* `content/`: the courses, one folder for each and one file for each lesson.
* `sync.py`: checks those files and copies them to the database.
* `openapi.py`: prints the API's description.
