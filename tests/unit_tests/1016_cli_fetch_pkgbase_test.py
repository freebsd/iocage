"""CLI tests for the fetch pkgbase options."""

import os
from unittest import mock

import pytest
from click.testing import CliRunner

from iocage_cli.fetch import cli as fetch_cli


def invoke(args):
    with mock.patch('iocage_cli.fetch.ioc.IOCage') as iocage_cls, \
            mock.patch('iocage_cli.fetch.ioc_common.check_release_newer'), \
            mock.patch('iocage_cli.fetch.ioc_common.logit'):
        result = CliRunner().invoke(fetch_cli, args)
    return result, iocage_cls


def test_help_lists_pkgbase_options():
    result = CliRunner().invoke(fetch_cli, ['--help'])

    assert result.exit_code == 0
    assert '--method' in result.output
    assert '--pkg-set-name' in result.output


def test_fetch_defaults_keep_legacy_server_and_method():
    result, iocage_cls = invoke(['-r', '15.1-RELEASE'])

    assert result.exit_code == 0, result.output
    kwargs = iocage_cls.return_value.fetch.call_args.kwargs
    assert kwargs['method'] is None
    assert kwargs['pkg_set_name'] == 'FreeBSD-set-minimal-jail'
    assert kwargs['server'] == 'download.freebsd.org'


def test_fetch_pkgbase_uses_pkgbase_server_default():
    result, iocage_cls = invoke(
        ['-m', 'pkgbase', '-r', '15.1-RELEASE']
    )

    assert result.exit_code == 0, result.output
    kwargs = iocage_cls.return_value.fetch.call_args.kwargs
    assert kwargs['method'] == 'pkgbase'
    assert kwargs['server'] is None
    assert kwargs['pkg_set_name'] == 'FreeBSD-set-minimal-jail'


def test_fetch_pkgbase_accepts_explicit_options():
    result, iocage_cls = invoke([
        '--method', 'PKGBASE', '-r', '15.1-RELEASE',
        '-s', 'https://mirror.example/pkgbase',
        '--pkg-set-name', 'FreeBSD-set-base',
    ])

    assert result.exit_code == 0, result.output
    kwargs = iocage_cls.return_value.fetch.call_args.kwargs
    assert kwargs['method'] == 'pkgbase'
    assert kwargs['server'] == 'https://mirror.example/pkgbase'
    assert kwargs['pkg_set_name'] == 'FreeBSD-set-base'


def test_fetch_unknown_method_falls_back_to_default():
    result, iocage_cls = invoke(
        ['-m', 'other', '-r', '15.1-RELEASE']
    )

    assert result.exit_code == 0, result.output
    kwargs = iocage_cls.return_value.fetch.call_args.kwargs
    assert kwargs['method'] == 'other'
    assert kwargs['server'] == 'download.freebsd.org'


def test_fetch_proxy_short_option_is_preserved():
    with mock.patch.dict(os.environ, {}, clear=False):
        result, iocage_cls = invoke([
            '-r', '15.1-RELEASE', '-S', 'http://proxy.example:3128'
        ])

        assert result.exit_code == 0, result.output
        assert os.environ['http_proxy'] == 'http://proxy.example:3128'
        assert os.environ['https_proxy'] == 'http://proxy.example:3128'
        kwargs = iocage_cls.return_value.fetch.call_args.kwargs
        assert 'proxy' not in kwargs


def test_fetch_pkgbase_plugin_mode_ignores_method_validation():
    result, iocage_cls = invoke(['--plugins', '-m', 'pkgbase'])

    assert result.exit_code == 0, result.output
    kwargs = iocage_cls.return_value.fetch.call_args.kwargs
    assert kwargs['method'] == 'pkgbase'
    assert kwargs['server'] == 'download.freebsd.org'


def test_fetch_pkgbase_requires_release():
    with mock.patch(
        'iocage_cli.fetch.ioc_common.logit',
        side_effect=RuntimeError('stop')
    ) as logit:
        result = CliRunner().invoke(fetch_cli, ['-m', 'pkgbase'])

    assert result.exit_code != 0
    assert 'requires --release' in logit.call_args.args[0]['message']


@pytest.mark.parametrize('args, message', [
    (['-m', 'pkgbase', '-r', '15.1-RELEASE', '--file'],
     'cannot be used with --file'),
    (['-m', 'pkgbase', '-r', '15.1-RELEASE', '-d', '/releases'],
     'cannot be used with --file'),
    (['-m', 'pkgbase', '-r', '15.1-RELEASE', '-F', 'base.txz'],
     'cannot be used with --files'),
])
def test_fetch_pkgbase_rejects_incompatible_options(args, message):
    with mock.patch(
        'iocage_cli.fetch.ioc_common.logit',
        side_effect=RuntimeError('stop')
    ) as logit:
        result = CliRunner().invoke(fetch_cli, args)

    assert result.exit_code != 0
    assert message in logit.call_args.args[0]['message']
