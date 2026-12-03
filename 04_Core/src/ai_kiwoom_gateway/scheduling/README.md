# Scheduling

## REST Scheduler v0.1

`RestScheduler` owns periodic trigger loops and one bounded request queue/worker.
Its responsibilities are:

- rate limiting via a per-collector minimum start interval;
- bounded request queueing with explicit queue-full rejection/counters;
- serialization of work for a collector (one worker; no concurrent collector calls);
- orderly stop: stop ticks, drain already accepted queue items, then stop worker.

The scheduler accepts caller-supplied request factories and async submit callbacks.
It does not instantiate collectors/transports, acquire credentials, resolve endpoint
policy, or enable live/Ops collection.

For Storage Writer integration, construct each `RestSchedule` via
`StorageIngestionHost.rest_schedule()`, attach the scheduler with
`StorageIngestionHost.attach_rest_scheduler()` before Host.start(), and let
Host.stop() own Scheduler shutdown before Storage Runtime shutdown.

Direct calls to `BaseRestCollector.collect()` outside the Host callback bypass
Host operation tracking and are not an approved scheduled invocation path.

This package currently has no production schedule registry or factory. Cadences,
request bodies, endpoint enablement and live collection require separate review.
