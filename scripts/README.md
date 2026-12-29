# scripts/

`sync-lab.js` (`npm run sync-lab`) replaces `public/python/` with the latest Python Lab. It copies from a clone of the public repo beside this one, and stops if that clone has changes or is behind.

`restart-demo.sh` (`make demo`) shows a workflow surviving the loss of every container. CI runs it too.

`check-reminders.sh` (`make check-reminders`) answers an exercise while Temporal is down, then checks that it reaches the workflow once Temporal is back. CI runs it too.

`check-drafting.sh` (`make check-drafting`) asks for a lesson, deletes every container, and checks that the lesson still comes. CI runs it too.

`check-private.sh` (`make check-private`) looks for email addresses, keys and your own private terms in what Git is about to make public. `check-private.test.sh` tests it.
