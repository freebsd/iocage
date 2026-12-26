# Running the tests

From the repository root, install the dependencies in a virtual environment
and run pytest as a regular user.

```sh
python -m pip install -r requirements.txt -r requirements-test.txt
python -m pytest
```

Pytest runs the unit tests and lists the prerequisites for skipped jail tests.
Use `python -m pytest --help` to see the available options.

## Jail tests on FreeBSD

**Use a disposable VM and an empty ZFS pool. The tests destroy the contents
of the selected pool.**

Start with no bridge interfaces in the VM. The VNET test checks that a jail
configured without a bridge leaves the host without one.

Install iocage from this checkout with `python -m pip install .`. Make sure
the same environment can import FreeBSD's `libzfs` module and has the
`iocage` command on its path. Run as root, replacing `pool` with the name of
the disposable pool.

```sh
python -m pytest --zpool=pool --release=15.2-RELEASE \
    --server=https://download.freebsd.org
```

The numbered tests share state. Run them in order so that pool activation
and release downloads happen before jail creation and cleanup.

- Add `--image` for export and import tests.
- Add `--dhcp`, `--jail_ip=<address>` or `--nat` for networking tests.
- Add `--nat --upgrade` for jail upgrades. Supported targets are
  `14.5-RELEASE`, `15.1-RELEASE` and `15.2-RELEASE`. The 15.2 test upgrades
  a jail from `15.1-RELEASE`.

## Coverage and style checks

Run these separately when needed.

```sh
python -m pytest --cov=iocage_lib --cov=iocage_cli
./flake8.sh
pycodestyle tests/unit_tests
```
