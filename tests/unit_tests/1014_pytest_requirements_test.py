"""Check jail test prerequisites without creating jails or touching ZFS."""
from types import SimpleNamespace

import pytest

from tests.conftest import missing_requirements


def test_upgrade_lists_all_missing_requirements(monkeypatch):
    monkeypatch.setattr('sys.platform', 'linux')
    monkeypatch.setattr('os.getuid', lambda: 1000)
    markers = {
        'require_root', 'require_zpool', 'require_nat', 'require_upgrade',
    }
    options = SimpleNamespace(zpool=None, nat=False, upgrade=False)

    assert set(missing_requirements(markers, options)) == {
        'FreeBSD', 'root privileges', '--zpool=<disposable_pool>',
        '--nat', '--upgrade',
    }


@pytest.mark.parametrize('network', ['dhcp', 'nat', 'jail_ip'])
def test_any_network_option_enables_networking(network):
    options = SimpleNamespace(dhcp=False, nat=False, jail_ip=None)
    markers = {'require_networking'}
    assert f'--{network}' in missing_requirements(markers, options)[0]

    setattr(options, network, '192.0.2.1' if network == 'jail_ip' else True)
    assert not missing_requirements(markers, options)
