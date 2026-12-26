.. index:: Advanced Usage
.. _Advanced Usage:

Advanced Usage
==============

.. index:: Clones
.. _Clones:

Clones
------

When a jail is cloned, iocage creates a ZFS clone filesystem.
Essentially, clones are cheap, lightweight, and writable snapshots.

A clone depends on its source snapshot and filesystem. To destroy the
source jail and preserve its clones, the clone must be promoted first.

.. index:: Create clones
.. _Create a Clone:

Create a Clone
++++++++++++++

To clone **www01** to **www02**, run:

:samp:`# iocage clone www01 --name www02`

Clone a jail from an existing snapshot with:

:samp:`# iocage clone www01@snapshotname --name www03`

.. index:: Promote a Clone
.. _Promoting a Clone:

Promoting a Clone
+++++++++++++++++

.. warning:: This functionality isn't fully added to iocage, and may not
   function as expected.

**To promote a cloned jail, run:**

:command:`iocage promote [UUID | NAME]`

This reverses the *clone* and *source* jail relationship. The clone
becomes the source and the source jail is demoted to a clone.

**The demoted jail can now be removed:**

:command:`iocage destroy [UUID | NAME]`

.. index:: Updating Jails
.. _Updating Jails:

Updating Jails
--------------

Updates are handled with the freebsd-update(8) utility. Jails can be
updated while they are stopped or running.

.. note:: The command :command:`iocage update [UUID | NAME]`
   automatically creates a backup snapshot of the jail given.

To create a backup snapshot manually, run:

:command:`iocage snapshot -n [snapshotname] [UUID | NAME]`

To update a jail to latest patch level, run:

:command:`iocage update [UUID | NAME]`

When updates are finished and the jail appears to function properly,
remove the snapshot:

:command:`iocage snapremove [UUID|NAME]@[snapshotname]`

To test updating without affecting a jail, create a clone and update the
clone the same way as outlined above.

To clone a jail, run:

:command:`iocage clone [UUID|NAME] --name [testupdate]`

.. note:: The **[-n | --name]** flag is optional. :command:`iocage`
   assigns a UUID to the jail if **[-n | --name]** is not used.

.. index:: Upgrade Jails
.. _Upgrading Jails:

Upgrading Jails
---------------

For a normal jail, :command:`iocage upgrade` uses freebsd-update(8).
This example upgrades *examplejail* from FreeBSD 15.1 to 15.2.

:samp:`# iocage upgrade examplejail -r 15.2-RELEASE`

The same command applies to basejails, but the target release and its
source tree (``src.txz``) must already be available locally.

.. index:: Auto-Boot
.. _AutoBoot:

Auto-boot
---------

Make sure :command:`iocage_enable="YES"` is set in :file:`/etc/rc.conf`.

To enable a jail to auto-boot during a system boot, simply run:

:samp:`# iocage set boot=on UUID|NAME`

.. note:: Setting :command:`boot=on` during jail creation starts the
   jail after the jail is created.

.. index:: Boot Priority
.. _Boot Priority:

Boot Priority
+++++++++++++

Boot order can be specified by setting the priority value:

:command:`iocage set priority=[20] [UUID|NAME]`

*Lower* values are higher in the boot priority.

.. index:: Depends Property
.. _Depends Property:

Depends Property
++++++++++++++++

Use the :literal:`depends` property to require other jails to start
before this one. It is space delimited. Jails listed as dependents
also wait to start if those jails have listed :literal:`depends`.

Example: :command:`iocage set depends=“foo bar” baz`

.. index:: Snapshot Management
.. _Snapshot Management:

Snapshot Management
-------------------

iocage supports transparent ZFS snapshot management out of the box.
Snapshots are point-in-time copies of data, a safety point to which a
jail can be reverted at any time. Initially, snapshots take up almost no
space, as only changing data is recorded.

You may use **ALL** as a target jail name for these commands if you want to target all jails at once.

List snapshots for a jail:

:command:`iocage snaplist [UUID|NAME]`

Create a new snapshot:

:command:`iocage snapshot [UUID|NAME]`

This creates a snapshot based on the current time.

:command:`iocage snapshot [UUID|NAME] -n [SNAPSHOT NAME]`

This creates a snapshot with the given name.

Delete a snapshot:

:command:`iocage snapremove [UUID|NAME] -n [SNAPSHOT NAME]`

Delete all snapshots from a jail (requires `-f / --force`):

:command:`iocage snapremove [UUID|NAME] -n ALL -f`

.. index:: Resource Limits
.. _Resource Limits:

Resource Limits
---------------

CPU affinity
++++++++++++

Use ``cpuset`` to choose which logical CPUs a jail can use. CPU IDs start at
0. List the available IDs on the host, then choose one from the list.
This example selects CPU 1.

.. code-block:: sh

   cpuset -g -s 0
   iocage set cpuset=1 examplejail

The change takes effect at startup or on a full restart with
:command:`iocage restart examplejail`. CPU affinity does not reserve a CPU
exclusively for the jail or require resource accounting.

Resource accounting
+++++++++++++++++++

FreeBSD GENERIC kernels include ``options RACCT`` and ``options RCTL``.
Custom kernels need both options for resource limits. Check whether the
host has resource accounting enabled.

.. code-block:: sh

   sysctl -n kern.racct.enable

If the result is ``0``, add ``kern.racct.enable="1"`` to
:file:`/boot/loader.conf`, reboot the host and verify that the command
prints ``1``.

Setting and checking limits
+++++++++++++++++++++++++++

Use ``action=amount`` to set a limit across all processes in a jail.
For example, limit the jail to 20% of one CPU's capacity.

.. code-block:: sh

   iocage set pcpu=deny=20 examplejail

A ``pcpu`` value of 100 represents one CPU's capacity and 200 represents
two CPUs. Use ``deny`` for CPU limits. Only the I/O resources ``readbps``,
``writebps``, ``readiops`` and ``writeiops`` support ``throttle``.

.. warning:: Limiting resident memory with ``memoryuse`` can cause severe
   thrashing and make the host unresponsive. The ``vmemoryuse`` property
   limits virtual address space and ``swapuse`` limits swap reservations
   and usage.

This example limits the jail's resident memory to 4 GiB.

.. code-block:: sh

   iocage set memoryuse=deny=4G examplejail

iocage applies configured limits at startup and attempts to apply changes
immediately to a running jail. Check the command output and inspect the
active rules and resource usage on the host. Use the jail name shown by
``jls -n name`` after the ``jail:`` prefix.

.. code-block:: sh

   rctl jail:ioc-examplejail
   rctl -hu jail:ioc-examplejail

To remove a limit, set its property to ``off``.

.. code-block:: sh

   iocage set memoryuse=off examplejail

See the `FreeBSD rctl(8) manual
<https://man.freebsd.org/cgi/man.cgi?query=rctl&sektion=8>`_
for supported resources, actions and units.

.. index:: Automatic Package Installation
.. _Automatic Package Installation:

Automatic Package Installation
------------------------------

Packages can be installed automatically at creation time!

Use the [-p | --pkglist] option at creation time, which needs to point
to a JSON file containing one package name per line.

.. note:: An Internet connection is required for automatic package
   installations, as :command:`pkg install` obtains packages from online
   repositories.

Create a :file:`pkgs.json` file and add package names to it.

:file:`pkgs.json`:

.. code-block:: json

   {
       "pkgs": [
       "nginx",
       "tmux"
       ]
   }

Now, create a jail and supply :file:`pkgs.json`:

:command:`iocage create -r [RELEASE] -p [path-to/pkgs.json] -n [NAME]`

.. note:: The **[-n | --name]** flag is optional. :command:`iocage`
   assigns a UUID to the jail if **[-n | --name]** is not used.

This installs **nginx** and **tmux** in the newly created jail.
