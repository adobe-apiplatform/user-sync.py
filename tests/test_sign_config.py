import logging
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import yaml

from user_sync.config.error import ConfigValidationError
from user_sync.config.sign_sync import SignConfigLoader, connector_schema
from user_sync.config.user_sync import DictConfig
from user_sync.connector.connector_sign import SignConnector
from user_sync.engine.common import AdobeGroup
from user_sync.engine.sign import SignSyncEngine
from user_sync.error import AssertionException

@pytest.fixture
def modify_sign_config(modify_config):
    def _modify_sign_config(key, value, merge=True):
        return modify_config('sign_root_config', key, value, merge)
    return _modify_sign_config

def test_loader_attributes(default_sign_args):
    """ensure that initial load of Sign config is correct"""

    config = SignConfigLoader(default_sign_args)
    assert isinstance(config.logger, logging.Logger)
    assert config.args == default_sign_args
    assert 'users' in config.invocation_options
    assert 'config_filename' in config.invocation_options
    assert isinstance(config.main_config, DictConfig)


def test_config_structure(default_sign_args):
    """ensure that Sign config test fixture is structured correctly"""
    _ = SignConfigLoader(default_sign_args)
    # nothing to assert here, if the config object is constructed without exceptions, then the test passes


def test_invocation_defaults(modify_sign_config):
    """ensure that invocation defaults are resolved correctly"""
    sign_config_file = modify_sign_config(['invocation_defaults', 'users'], 'all')
    args = {'config_filename': sign_config_file}
    config = SignConfigLoader(args)
    assert 'users' in config.invocation_options
    assert config.invocation_options['users'] == ['all']
    args = {'config_filename': sign_config_file, 'users': ['mapped']}
    config = SignConfigLoader(args)
    assert 'users' in config.invocation_options
    assert config.invocation_options['users'] == ['mapped']

def test_umg_setting(modify_sign_config):
    sign_config_file = modify_sign_config(['user_sync', 'umg'], True)
    args = {'config_filename': sign_config_file}
    config = SignConfigLoader(args)
    options = config.get_engine_options()
    assert 'umg' in options['user_sync']
    assert options['user_sync']['umg'] is True

def test_group_config(modify_sign_config):

    def load_sign_groups(group_config):
        sign_config_file = modify_sign_config(['user_management'], group_config)
        args = {'config_filename': sign_config_file}
        config = SignConfigLoader(args)
        return config.get_directory_groups()

    def check_mapping(mappings, name, priority, roles, sign_groups):
        assert name in mappings
        assert mappings[name]['priority'] == priority

    group_config = [
        {'directory_group': 'Test Group 1', 'sign_group': 'Sign Group 1'},
        {'directory_group': 'Test Group Admins 1', 'sign_group': None, 'group_admin': True, 'account_admin': False}
    ]
    group_mappings = load_sign_groups(group_config)
    check_mapping(group_mappings, 'Test Group 1', 0, [], ['Sign Group 1'])
    check_mapping(group_mappings, 'Test Group Admins 1', 1, ['GROUP_ADMIN'], [])

    group_config = [
        {'directory_group': 'Test Group Admins 1', 'sign_group': None, 'group_admin': True},
    ]
    group_mappings = load_sign_groups(group_config)
    check_mapping(group_mappings, 'Test Group Admins 1', 0, ['GROUP_ADMIN'], [])

    group_config = [
        {'directory_group': 'Test Group 1', 'sign_group': 'Sign Group 1', 'group_admin': True},
        {'directory_group': 'Test Group 1', 'sign_group': 'Sign Group 1', 'account_admin': True}
    ]
    group_mappings = load_sign_groups(group_config)
    check_mapping(group_mappings, 'Test Group 1', 0, ['GROUP_ADMIN', 'ACCOUNT_ADMIN'], ['Sign Group 1'])

    group_config = [
        {'directory_group': 'Test Group 1', 'sign_group': 'Sign Group 1'},
        {'directory_group': 'Test Group 2', 'sign_group': 'Sign Group 1'},
        {'directory_group': 'Test Group 2', 'sign_group': None, 'group_admin': True},
        {'directory_group': 'Test Group 2', 'sign_group': None, 'account_admin': True},
        {'directory_group': 'Test Group Admins 2', 'sign_group': None, 'account_admin': True}
    ]
    group_mappings = load_sign_groups(group_config)
    check_mapping(group_mappings, 'Test Group 1', 0, [], ['Sign Group 1'])
    check_mapping(group_mappings, 'Test Group 2', 1, ['GROUP_ADMIN', 'ACCOUNT_ADMIN'], ['Sign Group 1'])
    check_mapping(group_mappings, 'Test Group Admins 2', 4, ['ACCOUNT_ADMIN'], [])

    group_config = [
        {'directory_group': 'Test Group 1'},
        {'directory_group': 'Test Group 2', 'sign_group': 'Sign Group 1'},
        {'directory_group': 'Test Group 1', 'sign_group': 'Sign Group 2'},
        {'directory_group': 'Test Group 2', 'sign_group': 'Sign Group 2'},
    ]
    group_mappings = load_sign_groups(group_config)
    check_mapping(group_mappings, 'Test Group 1', 0, [], ['Sign Group 2'])
    check_mapping(group_mappings, 'Test Group 2', 1, [], ['Sign Group 1', 'Sign Group 2'])


def test_identity_module(test_resources, modify_sign_config):
    """ensure directory module name is correct"""

    args = {'config_filename': test_resources['sign_root_config']}
    config = SignConfigLoader(args)
    assert config.get_directory_connector_module_name() == 'ldap'

    sign_config_file = modify_sign_config(['identity_source', 'type'], 'okta')
    args = {'config_filename': sign_config_file}
    config = SignConfigLoader(args)
    assert config.get_directory_connector_module_name() == 'okta'


def test_identity_connector_options(default_sign_args):
    """ensure sign connector options are retrieved from Sign config handler"""
    options = {'username': 'ldapuser@example.com', 'password': 'password', 'host': 'ldap://host', 'base_dn': 'DC=example,DC=com', 'search_page_size': 200,
               'require_tls_cert': False, 'all_users_filter': '(&(objectClass=user)(objectCategory=person)(!(userAccountControl:1.2.840.113556.1.4.803:=2)))',
               'group_filter_format': '(&(|(objectCategory=group)(objectClass=groupOfNames)(objectClass=posixGroup))(cn={group}))',
               'group_member_filter_format': '(memberOf={group_dn})', 'user_email_format': '{mail}'}
    config = SignConfigLoader(default_sign_args)
    assert config.get_directory_connector_options('ldap') == options

    with pytest.raises(AssertionException):
        config.get_directory_connector_options('okta')


def test_target_config_options(default_sign_args, modify_sign_config):
    """ensure directory module name is correct"""
    # simple case
    config = SignConfigLoader(default_sign_args)
    target_options = config.get_target_options()
    print(target_options)
    assert target_options[SignConfigLoader.DEFAULT_ORG_NAME]['host'] == 'api.echosignstage.com'
    assert target_options[SignConfigLoader.DEFAULT_ORG_NAME]['integration_key'] == '[Sign API Key]'
    assert target_options[SignConfigLoader.DEFAULT_ORG_NAME]['admin_email'] == 'user@example.com'

    # complex case
    sign_config_file = modify_sign_config(['sign_orgs'], {'primary': 'connector-sign.yml', 'org2': 'connector-sign.yml'}, False)
    args = {'config_filename': sign_config_file}
    config = SignConfigLoader(args)
    target_options = config.get_target_options()
    assert 'org2' in target_options
    assert target_options['org2']['host'] == 'api.echosignstage.com'
    assert target_options['org2']['integration_key'] == '[Sign API Key]'
    assert target_options['org2']['admin_email'] == 'user@example.com'

    # invalid case
    sign_config_file = modify_sign_config(['sign_orgs'], {'org1': 'connector-sign.yml'}, False)
    args = {'config_filename': sign_config_file}
    config = SignConfigLoader(args)
    # 'sign_orgs' must specify a config with the key 'primary'
    with pytest.raises(AssertionException):
        config.get_target_options()


@pytest.mark.parametrize('credential', [
    {'integration_key': 'plaintext-key'},
    {'secure_integration_key_key': 'AdobeSignCreds'},
])
def test_connector_schema_credentials(credential):
    options = {
        'host': 'api.echosignstage.com',
        'admin_email': 'user@example.com',
        **credential,
    }
    assert connector_schema().validate(options) == options


@pytest.fixture
def load_sign_credentials(test_resources, modify_sign_config):
    def load(credentials, org_name='primary'):
        with open(test_resources['sign']) as f:
            options = yaml.safe_load(f)
        options.pop('integration_key')
        options.update(credentials)
        connector_path = Path(test_resources['sign']).with_name(f'connector-sign-{org_name}.yml')
        with connector_path.open('w') as f:
            yaml.safe_dump(options, f)
        orgs = {'primary': test_resources['sign'], org_name: str(connector_path)}
        config_path = modify_sign_config(['sign_orgs'], orgs, merge=False)
        config = SignConfigLoader({'config_filename': config_path})
        return config.get_target_options()[org_name]
    return load


@pytest.fixture
def sign_credential_mocks(monkeypatch):
    backend = MagicMock()
    backend.name = 'test-keyring'
    password = MagicMock(return_value='stored-api-key')
    client = MagicMock()
    monkeypatch.setattr('keyring.get_keyring', MagicMock(return_value=backend))
    monkeypatch.setattr('keyring.get_password', password)
    monkeypatch.setattr('user_sync.connector.connector_sign.SignClient', client)
    monkeypatch.setattr('user_sync.connector.connector_sign.SignCache', MagicMock())
    return password, client


@pytest.mark.parametrize('org_name', ['primary', 'secondary'])
@pytest.mark.parametrize('secure', [False, True])
def test_sign_connector_credentials(load_sign_credentials, sign_credential_mocks, tmp_path, org_name, secure):
    password, client = sign_credential_mocks
    credentials = ({'secure_integration_key_key': 'AdobeSignCreds'} if secure
                   else {'integration_key': 'plaintext-api-key'})
    options = load_sign_credentials(credentials, org_name)

    SignConnector(options, org_name, True, {}, {'path': str(tmp_path)})

    client.assert_called_once()
    assert client.call_args.kwargs['integration_key'] == ('stored-api-key' if secure else 'plaintext-api-key')
    assert client.call_args.kwargs['admin_email'] == 'user@example.com'
    assert client.call_args.kwargs['host'] == 'api.echosignstage.com'
    if secure:
        password.assert_called_once_with(service_name='AdobeSignCreds', username='user@example.com')
    else:
        password.assert_not_called()


@pytest.mark.parametrize('stored_value', [None, ''])
def test_sign_connector_missing_stored_credential(load_sign_credentials, sign_credential_mocks, tmp_path, stored_value):
    password, client = sign_credential_mocks
    password.return_value = stored_value
    options = load_sign_credentials({'secure_integration_key_key': 'AdobeSignCreds'})

    with pytest.raises(AssertionException, match='No value in secure storage') as error:
        SignConnector(options, 'primary', True, {}, {'path': str(tmp_path)})

    assert 'user@example.com' in str(error.value)
    assert 'AdobeSignCreds' in str(error.value)
    password.assert_called_once_with(service_name='AdobeSignCreds', username='user@example.com')
    client.assert_not_called()


def test_sign_connector_secure_storage_error(load_sign_credentials, sign_credential_mocks, tmp_path):
    password, client = sign_credential_mocks
    password.side_effect = RuntimeError('backend unavailable')
    options = load_sign_credentials({'secure_integration_key_key': 'AdobeSignCreds'})

    with pytest.raises(AssertionException, match='Error accessing secure storage: backend unavailable'):
        SignConnector(options, 'primary', True, {}, {'path': str(tmp_path)})

    client.assert_not_called()


def test_sign_connector_conflicting_credentials(load_sign_credentials, sign_credential_mocks, tmp_path):
    password, client = sign_credential_mocks
    options = load_sign_credentials({'integration_key': 'plaintext-api-key'})
    options['secure_integration_key_key'] = 'AdobeSignCreds'

    with pytest.raises(AssertionException, match='cannot contain setting for both "integration_key" and "secure_integration_key_key"'):
        SignConnector(options, 'primary', True, {}, {'path': str(tmp_path)})

    password.assert_not_called()
    client.assert_not_called()


@pytest.mark.parametrize('org_name', ['primary', 'secondary'])
@pytest.mark.parametrize('credentials', [{}, {'secure_integration_key': 'AdobeSignCreds'}])
def test_sign_connector_invalid_credential_config(load_sign_credentials, org_name, credentials):
    with pytest.raises(ConfigValidationError):
        load_sign_credentials(credentials, org_name)


def test_logging_config(default_sign_args):
    config = SignConfigLoader(default_sign_args)
    logging_config = config.get_logging_config()
    assert logging_config.get_bool('log_to_file') is True
    assert logging_config.get_string('file_log_directory').endswith('sign_logs')
    assert logging_config.get_string('file_log_name_format') == '{:%Y-%m-%d}-sign.log'
    assert logging_config.get_string('file_log_level') == 'info'
    assert logging_config.get_string('console_log_level') == 'debug'


def test_engine_options(modify_sign_config):
    sign_config_file = modify_sign_config(['user_sync'], {'sign_only_limit': 1000})
    args = {'config_filename': sign_config_file}
    config = SignConfigLoader(args)
    options = config.get_engine_options()
    # ensure rule options dict is initialized from default_options
    for k in SignSyncEngine.default_options:
        assert k in options
    # ensure rule options dict is updated with invocation_options
    for k in config.invocation_options:
        assert k in options
    # ensure that we didn't accidentally introduce any new keys in get_engine_options()
    assert not (set(SignSyncEngine.default_options.keys()) | set(config.invocation_options.keys())) - set(options.keys())
    assert options['user_sync']['sign_only_limit'] == 1000


def test_load_invocation_options(modify_sign_config):
    sign_config_file = modify_sign_config(['invocation_defaults'], {'users': 'mapped', 'test_mode': False})
    args = {'config_filename': sign_config_file}
    config = SignConfigLoader(args)
    options = config.load_invocation_options()
    assert options['directory_group_mapped'] is True

def test_load_primary_group_rules_umg_false(modify_sign_config):
    sign_config_file =modify_sign_config(['user_sync', 'umg'], False)
    args = {'config_filename': sign_config_file}
    config = SignConfigLoader(args)
    result = config.load_primary_group_rules(False)
    assert result == []

def test_load_primary_group_rules_umg_true_empty(modify_sign_config):
    sign_config_file = modify_sign_config(['user_sync', 'umg'], True)
    args = {'config_filename': sign_config_file}
    config = SignConfigLoader(args)
    result = config.load_primary_group_rules(True)
    expected_result = [
        {
            'sign_groups': {'sign group 1', 'sign group 2'},
            'primary_group': 'Sign Group 2'
        }
    ]
    assert result == expected_result

