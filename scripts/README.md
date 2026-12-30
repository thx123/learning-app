# scripts/

`sync-lab.js` (`npm run sync-lab`) replaces `public/python/` with the latest Python Lab. It copies from a clone of the public repo beside this one, and stops if that clone has changes or is behind.

`demo-crash.sh` (`make demo-crash`) asks for a lesson and a review, deletes every container while both workflows wait, and checks that they go on. CI runs it too.

`check-private.sh` (part of `make check`) looks for email addresses, keys and your own private terms in what Git is about to make public. `check-private.test.sh` tests it.
