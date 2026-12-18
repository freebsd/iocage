"""Unit tests for fetching FreeBSD releases through pkgbase."""

import os
import subprocess
from unittest import mock

import pytest

from iocage_lib.ioc_fetch import IOCFetch


def make_fetch(**kwargs):
    fetch = IOCFetch.__new__(IOCFetch)
    fetch.pool = 'tank'
    fetch.iocroot = '/iocroot'
    fetch.server = kwargs.get('server', 'https://pkg.freebsd.org/')
    fetch.method = kwargs.get('method', 'pkgbase')
    fetch.pkg_set_name = kwargs.get(
        'pkg_set_name', 'FreeBSD-set-minimal-jail'
    )
    fetch.release = kwargs.get('release', '15.1-RELEASE')
    fetch.arch = kwargs.get('arch', 'amd64')
    fetch._file = kwargs.get('_file', False)
    fetch.root_dir = kwargs.get('root_dir', None)
    fetch.verify = kwargs.get('verify', True)
    fetch.update = kwargs.get('update', True)
    fetch.silent = True
    fetch.callback = None
    fetch.http = True
    fetch.eol = True
    fetch.files = ()
    fetch.files_left = []
    fetch.zpool = mock.Mock()
    return fetch


def mock_isdir(verify=True):
    def isdir(path):
        if path.startswith('/usr/share/keys'):
            return verify
        return False

    return isdir


def run_pkgbase(fetch, temp_dir, returncode=0, stdout=b'ok\n'):
    captured = {'commands': [], 'configs': []}

    def run(command, **kwargs):
        captured['commands'].append(list(command))
        repo_option = next(
            arg for arg in command if arg.startswith('REPOS_DIR=')
        )
        repo_dir = repo_option.split('=', 1)[1]
        config_path = os.path.join(repo_dir, 'pkgbase.conf')
        with open(config_path) as config:
            captured['configs'].append(config.read())
        return subprocess.CompletedProcess(command, returncode, stdout)

    with mock.patch(
        'iocage_lib.ioc_fetch.os.path.isdir',
        side_effect=mock_isdir(fetch.verify)
    ), mock.patch(
        'iocage_lib.ioc_fetch.tempfile.mkdtemp',
        return_value=str(temp_dir)
    ), mock.patch(
        'iocage_lib.ioc_fetch.shutil.which',
        side_effect=lambda name: '/usr/sbin/pkg-static'
        if name == 'pkg-static' else None
    ), mock.patch(
        'iocage_lib.ioc_fetch.su.run', side_effect=run
    ), mock.patch(
        'iocage_lib.ioc_fetch.iocage_lib.ioc_common.logit'
    ) as logit:
        fetch.fetch_pkgbase_release()

    return captured, logit


def test_init_resolves_server_and_release_defaults():
    with mock.patch('iocage_lib.ioc_fetch.iocage_lib.ioc_json.IOCJson') as \
            iocjson, mock.patch('iocage_lib.ioc_fetch.Pool'):
        iocjson.return_value.json_get_value.side_effect = lambda key: {
            'pool': 'tank', 'iocroot': '/iocroot'
        }[key]

        fetch = IOCFetch('15.1-release', method='pkgbase')
        assert fetch.method == 'pkgbase'
        assert fetch.server == 'https://pkg.freebsd.org/'
        assert fetch.release == '15.1-RELEASE'
        assert fetch.pkg_set_name == 'FreeBSD-set-minimal-jail'

        fetch = IOCFetch(
            '15.1-RELEASE', method='pkgbase',
            pkg_set_name='FreeBSD-set-base'
        )
        assert fetch.pkg_set_name == 'FreeBSD-set-base'

        fetch = IOCFetch('15.1-RELEASE', method='other')
        assert fetch.server == 'download.freebsd.org'
        assert fetch.release == '15.1-RELEASE'

        fetch = IOCFetch('15.1-RELEASE')
        assert fetch.server == 'download.freebsd.org'


def test_fetch_release_dispatches_pkgbase():
    fetch = make_fetch()
    fetch.fetch_pkgbase_release = mock.Mock(return_value='done')

    assert fetch.fetch_release() == 'done'
    fetch.fetch_pkgbase_release.assert_called_once_with(_list=False)


def test_pkgbase_install_builds_repo_config_and_commands(tmp_path):
    fetch = make_fetch(
        server='mirror.example/pkgbase/', release='15.1-RELEASE-p2',
        pkg_set_name='FreeBSD-set-base'
    )
    temp_dir = tmp_path / 'pkgbase-tmp'
    captured, _ = run_pkgbase(fetch, temp_dir)
    commands = captured['commands']

    assert len(commands) == 2
    assert commands[0][0] == '/usr/sbin/pkg-static'
    assert commands[0][1:3] == [
        '-r', '/iocroot/releases/15.1-RELEASE-p2/root'
    ]
    assert 'ABI=FreeBSD:15:amd64' in commands[0]
    assert 'PKG_CACHEDIR=/iocroot/download/15.1-RELEASE-p2' in commands[0]
    assert commands[0][-4:] == [
        'install', '-q', '-y', 'FreeBSD-set-base'
    ]
    assert commands[1][-3:] == ['upgrade', '-q', '-y']
    assert 'https://mirror.example/pkgbase/FreeBSD:15:amd64/' \
           'base_release_1"' in captured['configs'][0]
    assert 'signature_type: "fingerprints"' in captured['configs'][0]
    assert 'fingerprints: "/usr/share/keys/pkgbase-15"' in \
        captured['configs'][0]
    assert not temp_dir.exists()
    assert fetch.zpool.create_dataset.call_count == 2


def test_pkgbase_noupdate_skips_upgrade(tmp_path):
    fetch = make_fetch(update=False)
    captured, _ = run_pkgbase(fetch, tmp_path / 'tmp')

    assert len(captured['commands']) == 1
    assert 'upgrade' not in captured['commands'][0]


@pytest.mark.parametrize(
    'release, arch, expected_url',
    [
        ('15.0-RELEASE', 'amd64',
         'https://pkg.freebsd.org/FreeBSD:15:amd64/'
         'base_release_0'),
        ('14.5-RELEASE', 'amd64',
         'https://pkg.freebsd.org/FreeBSD:14:amd64/'
         'base_release_5'),
        ('15.1-RELEASE', 'arm64',
         'https://pkg.freebsd.org/FreeBSD:15:aarch64/'
         'base_release_1'),
    ],
)
def test_pkgbase_repo_names_use_release_minor(
    tmp_path, release, arch, expected_url
):
    fetch = make_fetch(
        release=release, arch=arch, update=False, verify=False
    )
    captured, _ = run_pkgbase(fetch, tmp_path / 'tmp')

    assert f'url: "{expected_url}"' in captured['configs'][0]
    assert 'ABI=' + expected_url.split('/', 3)[3].split('/')[0] in \
        captured['commands'][0]


def test_pkgbase_noverify_disables_signature_checks(tmp_path):
    fetch = make_fetch(verify=False, update=False)
    captured, _ = run_pkgbase(fetch, tmp_path / 'tmp')

    assert 'signature_type: "none"' in captured['configs'][0]
    assert 'fingerprints:' not in captured['configs'][0]


@pytest.mark.parametrize('kwargs, message', [
    ({'release': None}, 'requires --release'),
    ({'release': 'CURRENT'}, 'requires a release'),
    ({'pkg_set_name': '-bad'}, 'Invalid pkgbase set name'),
    ({'_file': True}, 'cannot be used with --file'),
    ({'root_dir': '/releases'}, 'cannot be used with --file'),
])
def test_pkgbase_validation_errors(kwargs, message):
    fetch = make_fetch(**kwargs)

    with mock.patch(
        'iocage_lib.ioc_fetch.iocage_lib.ioc_common.logit'
    ) as logit:
        fetch.fetch_pkgbase_release()

    assert message in logit.call_args.args[0]['message']


def test_pkgbase_listing_is_rejected():
    fetch = make_fetch()

    with mock.patch(
        'iocage_lib.ioc_fetch.iocage_lib.ioc_common.logit'
    ) as logit:
        fetch.fetch_release(_list=True)

    assert 'release listing' in logit.call_args.args[0]['message']


def test_pkgbase_invalid_server_is_rejected():
    fetch = make_fetch(verify=False, server='https://bad.example/"x')

    with mock.patch(
        'iocage_lib.ioc_fetch.iocage_lib.ioc_common.logit'
    ) as logit:
        fetch.fetch_pkgbase_release()

    assert 'invalid characters' in logit.call_args.args[0]['message']


def test_pkgbase_missing_keys_errors():
    fetch = make_fetch(verify=True)

    with mock.patch(
        'iocage_lib.ioc_fetch.os.path.isdir',
        side_effect=mock_isdir(False)
    ), mock.patch(
        'iocage_lib.ioc_fetch.iocage_lib.ioc_common.logit'
    ) as logit:
        fetch.fetch_pkgbase_release()

    assert 'signing keys not found' in \
        logit.call_args.args[0]['message']


def test_pkgbase_missing_pkg_binary_errors():
    fetch = make_fetch(verify=False)

    with mock.patch(
        'iocage_lib.ioc_fetch.os.path.isdir', side_effect=mock_isdir()
    ), mock.patch(
        'iocage_lib.ioc_fetch.shutil.which', return_value=None
    ), mock.patch(
        'iocage_lib.ioc_fetch.iocage_lib.ioc_common.logit'
    ) as logit:
        fetch.fetch_pkgbase_release()

    assert 'requires pkg or pkg-static' in \
        logit.call_args.args[0]['message']


def test_pkgbase_command_failure_reports_output(tmp_path):
    fetch = make_fetch(update=True)
    captured, logit = run_pkgbase(
        fetch, tmp_path / 'tmp', returncode=1, stdout=b'pkg failed\n'
    )

    assert len(captured['commands']) == 1
    assert 'pkgbase command failed' in \
        logit.call_args.args[0]['message']
    assert 'pkg failed' in logit.call_args.args[0]['message']


def test_pkgbase_oserror_is_reported():
    fetch = make_fetch(update=False)

    with mock.patch(
        'iocage_lib.ioc_fetch.os.path.isdir', side_effect=mock_isdir()
    ), mock.patch(
        'iocage_lib.ioc_fetch.tempfile.mkdtemp', return_value='/tmp/tmp'
    ), mock.patch('iocage_lib.ioc_fetch.shutil.rmtree'), mock.patch(
        'iocage_lib.ioc_fetch.os.makedirs'
    ), mock.patch(
        'iocage_lib.ioc_fetch.shutil.which',
        return_value='/usr/sbin/pkg-static'
    ), mock.patch(
        'iocage_lib.ioc_fetch.open', mock.mock_open(), create=True
    ), mock.patch(
        'iocage_lib.ioc_fetch.su.run', side_effect=OSError('no exec')
    ), mock.patch(
        'iocage_lib.ioc_fetch.iocage_lib.ioc_common.logit'
    ) as logit:
        fetch.fetch_pkgbase_release()

    assert 'Failed to run pkgbase: no exec' in \
        logit.call_args.args[0]['message']


def test_iocage_fetch_passes_pkgbase_options():
    from iocage_lib.iocage import IOCage

    jail = IOCage.__new__(IOCage)
    jail.silent = False
    jail.callback = None

    with mock.patch(
        'iocage_lib.iocage.ioc_common.checkoutput', return_value='FreeBSD'
    ), mock.patch(
        'iocage_lib.iocage.os.uname', return_value=('', '', '', '', 'amd64')
    ), mock.patch('iocage_lib.ioc_fetch.IOCFetch') as fetch_cls:
        jail.fetch(
            release='15.1-RELEASE', method='pkgbase',
            pkg_set_name='FreeBSD-set-base', server=None
        )

    fetch_cls.assert_called_once()
    _, kwargs = fetch_cls.call_args
    assert kwargs['method'] == 'pkgbase'
    assert kwargs['pkg_set_name'] == 'FreeBSD-set-base'
    assert 'files' not in kwargs
    assert fetch_cls.call_args.args[0] == '15.1-RELEASE'


def test_iocage_fetch_default_method_unchanged():
    from iocage_lib.iocage import IOCage

    jail = IOCage.__new__(IOCage)
    jail.silent = False
    jail.callback = None

    with mock.patch(
        'iocage_lib.iocage.ioc_common.checkoutput', return_value='FreeBSD'
    ), mock.patch(
        'iocage_lib.iocage.os.uname', return_value=('', '', '', '', 'amd64')
    ), mock.patch('iocage_lib.ioc_fetch.IOCFetch') as fetch_cls:
        jail.fetch(release='15.1-RELEASE', method='other')

    fetch_cls.assert_called_once()
    _, kwargs = fetch_cls.call_args
    assert kwargs['method'] == 'other'
    assert kwargs['files'] == [
        'MANIFEST', 'base.txz', 'lib32.txz', 'src.txz'
    ]
    assert kwargs['hardened'] is False
