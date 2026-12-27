# temporal/

Used by `compose.yaml` to set up a Temporal server for development. It has no sign-in, so it only listens on this computer.

* `setup-postgres.sh`: creates Temporal's databases, or updates them after an upgrade.
* `create-namespace.sh`: creates the namespace that the worker uses. Finished workflows are kept for 30 days.
* `server-settings.yaml`: the server doesn't start without it.
