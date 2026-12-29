# scripts/

`sync-lab.js` (`npm run sync-lab`) replaces `public/python/` with the latest Python Lab. It copies from a clone of the public repo beside this one, and stops if that clone has changes or is behind.

`demo-crash.sh` (`make demo-crash`) shows a workflow surviving the loss of every container. CI runs it too.

`check-reminders.sh` answers an exercise while Temporal is down, then checks that it reaches the workflow once Temporal is back. CI runs it too.

`check-drafting.sh` asks for a lesson, deletes every container, and checks that the lesson still comes. CI runs it too.

`check-private.sh` (part of `make check`) looks for email addresses, keys and your own private terms in what Git is about to make public. `check-private.test.sh` tests it.
