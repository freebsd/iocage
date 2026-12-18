"""Unit tests for preparing basejail directories from pkgbase releases."""

import subprocess
from unittest import mock

from iocage_lib.ioc_create import IOCCreate


def test_reset_basejail_dir_clears_flags_before_removal():
    destination = '/iocroot/jails/test/root/lib'

    with mock.patch(
        'iocage_lib.ioc_create.os.path.lexists', return_value=True
    ) as lexists, mock.patch(
        'iocage_lib.ioc_create.su.run'
    ) as run, mock.patch(
        'iocage_lib.ioc_create.su.Popen'
    ) as popen:
        IOCCreate._reset_basejail_dir(destination)

    lexists.assert_called_once_with(destination)
    run.assert_called_once_with(
        ['chflags', '-R', '0', destination],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    popen.assert_called_once_with(['rm', '-r', '-f', destination])
    popen.return_value.communicate.assert_called_once_with()


def test_reset_basejail_dir_skips_chflags_when_missing():
    destination = '/iocroot/jails/test/root/lib'

    with mock.patch(
        'iocage_lib.ioc_create.os.path.lexists', return_value=False
    ), mock.patch(
        'iocage_lib.ioc_create.su.run'
    ) as run, mock.patch(
        'iocage_lib.ioc_create.su.Popen'
    ) as popen:
        IOCCreate._reset_basejail_dir(destination)

    run.assert_not_called()
    popen.assert_called_once_with(['rm', '-r', '-f', destination])
