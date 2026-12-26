"""Isolated package installation fixtures shared by creation regressions."""

import contextlib
import logging

from types import SimpleNamespace
from unittest import mock

import pytest

from iocage_lib import ioc_common, ioc_create, ioc_exceptions


@pytest.fixture
def package_install(monkeypatch):
    create = ioc_create.IOCCreate.__new__(ioc_create.IOCCreate)
    create.pkglist = ['missing-package', 'nano']
    create.plugin = create.silent = False
    create.callback = None
    create.log = logging.getLogger('iocage')
    state = SimpleNamespace(running=False, jid='42')
    outcomes, attempts, logs = {}, {}, []

    def start_jail(*args, on_created=None, **kwargs):
        state.running = True
        if on_created:
            on_created(state.jid)

    start = mock.Mock(side_effect=start_jail)
    stop = mock.Mock(
        side_effect=lambda *a, **k: setattr(state, 'running', False))
    listing = mock.Mock()
    listing.list_get_jid.side_effect = lambda _: (state.running, state.jid)
    original_log = ioc_common.logit

    def log(content, **kwargs):
        logs.append(content)
        return original_log(content, **kwargs)

    @contextlib.contextmanager
    def execute(command, *args, **kwargs):
        key = command[-1] if command[1] == 'install' else 'upgrade'
        attempts[key] = attempts.get(key, 0) + 1
        values = outcomes.get(key, [])
        error = values.pop(0) if values else None

        def output():
            if error is not None:
                raise ioc_exceptions.CommandFailed(error)
            yield b'', b''

        yield output()

    bootstrap = mock.Mock(
        return_value=SimpleNamespace(returncode=0, stdout=b''))
    monkeypatch.setattr(ioc_common, 'INTERACTIVE', False)
    monkeypatch.setattr(ioc_common, 'logit', log)
    monkeypatch.setattr(ioc_create.iocage_lib.ioc_list, 'IOCList',
                        mock.Mock(return_value=listing))
    monkeypatch.setattr(ioc_create.iocage_lib.ioc_start, 'IOCStart', start)
    # Exercise IOCStop's JID check without touching a real jail.
    monkeypatch.setattr(ioc_create.iocage_lib.ioc_json, 'IOCJson',
                        mock.MagicMock())
    monkeypatch.setattr(ioc_create.iocage_lib.ioc_stop.IOCStop,
                        '__stop_jail__', stop)
    monkeypatch.setattr(ioc_create.iocage_lib.ioc_exec, 'IOCExec', execute)
    monkeypatch.setattr(ioc_create.su, 'run', bootstrap)
    return SimpleNamespace(create=create, state=state, outcomes=outcomes,
                           attempts=attempts, logs=logs, start=start, stop=stop,
                           bootstrap=bootstrap)
