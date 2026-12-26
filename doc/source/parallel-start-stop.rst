.. _Parallel Start and Stop:

Parallel start and stop
=======================

Parallel execution is optional. Existing commands remain sequential unless
``--parallel`` is supplied::

    iocage start --parallel ALL
    iocage stop --parallel --rc
    iocage start --parallel --jobs 4 database cache web
    iocage stop --parallel --jobs 4 database cache web

Start processes lower numeric priorities first; stop processes higher priorities
first. Each group finishes before the next begins. By default, every independent
jail in a group can run concurrently. ``--jobs N`` limits the number of active
operations and requires a positive integer and ``--parallel``.

Named jails are resolved and deduplicated before dispatch. Their priorities,
rather than argument order, determine parallel execution order. Do not combine
``ALL`` with names or ``--rc`` with names. Already-running starts and
already-stopped stops are skipped. An empty boot selection succeeds.
Templates are excluded from ``ALL`` and ``--rc`` selections. Bulk starts also
log and skip stopped jails with unsupported types. Selecting one by name or
requiring it as a stopped dependency fails preflight.

Dependencies and failures
-------------------------

For start, stopped ``depends`` prerequisites are included even if they were not
selected or have ``boot=off``. Shared prerequisites start once. A stopped
prerequisite must have an earlier or equal priority; an already-running
prerequisite is satisfied regardless of its priority. Same-priority dependents
wait for their prerequisites to finish successfully. Missing prerequisites,
cycles, and conflicting priorities fail preflight.

If a start fails, the command completes other eligible operations in that group,
skips failed dependents, and does not begin later groups. Stop attempts every
group even when one jail fails. Failures are reported by jail name and produce a
nonzero exit status. ``--ignore`` continues eligible work and suppresses the
aggregate exception; preflight errors remain fatal.
If setup fails after jail creation, iocage stops that jail instance so a retry
runs the prerequisite's startup hooks before starting its dependents.

The ``depends`` property controls startup only. Same-priority stops run
together. Use different priorities when shutdown order matters. ``--force``
retains its usual meaning and bypasses pre-stop actions for every selected jail.

.. note::
   Completion means that iocage's lifecycle operation, including its hooks, has
   finished. It does not establish application readiness. Use suitable startup
   hooks if a dependent application must wait for a service health check.

Address reservations are shared within one invocation. Dynamic devfs allocation
and NAT rule updates are protected by resource locks. Avoid concurrent invocations
of start and stop. Callbacks run one at a time and may run on worker threads.
Output from different jails can interleave. The final failure summary is
sorted by jail name. An interruption prevents new operations from starting
and waits for active workers to finish. Completed operations remain in effect.

Shared NAT rules
----------------

Suppose ``web`` forwards host port 8080 and ``mail`` forwards 2525. If each
built an update from the same old rules, the last write would drop the other
jail's forward. Start and stop both use ``ioc_nat`` to read the applied
mappings, add or remove one jail, and install the result under the same lock.
Stopping ``web`` then releases 8080 while 2525 still reaches ``mail``.

After a successful firewall update, iocage records each jail's ID (JID),
IPv4 address, interface, and forwards under ``/var/run/iocage_nat``. Port
checks, firewall reloads, and plugin portal URLs use these settings until
a restart applies configuration edits. Install this version with NAT jails
stopped. Shared rules such as PF's anchor hooks can remain installed after
the last jail stops.

PF keeps jail translations in the ``iocage-nat`` anchor and attaches it to
the host ruleset on first use. PF jails can use different external interfaces.
Before publishing forwards, iocage checks host redirects in the root ruleset
and its reachable anchors, including rules that select an interface group.
A conflicting redirect or host-owned rule in ``iocage-nat`` blocks startup.

IPFW jails share NAT instance 462 and must use the same external interface.
iocage labels its IPFW routes and leaves unrelated rules in place.
Installed forwards stay reserved while their rule set is disabled.
If stopping a jail would overwrite a host redirect, iocage reports the
conflict before running the jail's shutdown hooks.
Stopping a jail withdraws its forwards before its address can be reused.

.. note::
   Older versions can leave unlabelled IPFW rules 100 and 101 pointing to
   NAT instance 462 after all jails stop. These rules block NAT startup.
   Before restarting the jails, check ``ipfw -S list`` and
   ``ipfw nat show config``. Remove only rules and NAT state that you have
   confirmed belong to the old installation. If the host uses instance 462,
   resolve that conflict first.

Boot and shutdown
-----------------

The rc script supports these settings in ``/etc/rc.conf``::

    iocage_parallel="YES"
    iocage_parallel_jobs="4"
    iocage_program="/usr/local/bin/iocage"

``iocage_parallel`` defaults to ``NO``. Leave ``iocage_parallel_jobs`` unset or
empty for whole-group concurrency. ``iocage_program`` defaults to the packaged
executable and can select a separate installation. Both boot and shutdown use
the same settings and select ``boot=on`` jails.

Functional tests
----------------

Follow the setup in ``tests/README.md`` on a disposable FreeBSD host and
ZFS pool. Before creating any jails, the parallel tests check that the
active iocage pool matches ``--zpool``.

The NAT tests carry the ``require_networking`` and ``require_nat`` markers.
They require ``--nat``, change the host firewall and need an external route.
Use ``--ping_ip`` to choose the connectivity check destination.
