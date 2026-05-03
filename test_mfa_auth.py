"""
Tests for MFA authentication module.
"""

import unittest
from unittest.mock import patch, MagicMock
from botocore.exceptions import ClientError

from mfa_auth import get_mfa_serial_number, get_iam_username, get_mfa_session


class TestGetMfaSerialNumber(unittest.TestCase):

    @patch('mfa_auth.boto3.client')
    def test_returns_serial_when_device_exists(self, mock_client_cls):
        mock_iam = MagicMock()
        mock_client_cls.return_value = mock_iam
        mock_iam.list_mfa_devices.return_value = {
            'MFADevices': [{'SerialNumber': 'arn:aws:iam::123:mfa/user'}]
        }
        result = get_mfa_serial_number()
        self.assertEqual(result, 'arn:aws:iam::123:mfa/user')

    @patch('mfa_auth.boto3.client')
    def test_returns_none_when_no_devices(self, mock_client_cls):
        mock_iam = MagicMock()
        mock_client_cls.return_value = mock_iam
        mock_iam.list_mfa_devices.return_value = {'MFADevices': []}
        result = get_mfa_serial_number()
        self.assertIsNone(result)

    @patch('mfa_auth.boto3.client')
    def test_returns_none_on_access_denied(self, mock_client_cls):
        mock_iam = MagicMock()
        mock_client_cls.return_value = mock_iam
        mock_iam.list_mfa_devices.side_effect = ClientError(
            {'Error': {'Code': 'AccessDenied', 'Message': 'denied'}}, 'ListMFADevices'
        )
        result = get_mfa_serial_number()
        self.assertIsNone(result)


class TestGetIamUsername(unittest.TestCase):

    @patch('mfa_auth.boto3.client')
    def test_extracts_username_from_arn(self, mock_client_cls):
        mock_sts = MagicMock()
        mock_client_cls.return_value = mock_sts
        mock_sts.get_caller_identity.return_value = {
            'Arn': 'arn:aws:iam::123456789012:user/johndoe'
        }
        result = get_iam_username()
        self.assertEqual(result, 'johndoe')

    @patch('mfa_auth.boto3.client')
    def test_returns_none_for_non_user_arn(self, mock_client_cls):
        mock_sts = MagicMock()
        mock_client_cls.return_value = mock_sts
        mock_sts.get_caller_identity.return_value = {
            'Arn': 'arn:aws:sts::123456789012:assumed-role/MyRole/session'
        }
        result = get_iam_username()
        self.assertIsNone(result)


class TestGetMfaSession(unittest.TestCase):

    @patch('mfa_auth.boto3.client')
    def test_returns_credentials(self, mock_client_cls):
        mock_sts = MagicMock()
        mock_client_cls.return_value = mock_sts
        mock_sts.get_session_token.return_value = {
            'Credentials': {
                'AccessKeyId': 'AKIA_TEMP',
                'SecretAccessKey': 'secret_temp',
                'SessionToken': 'token_temp',
            }
        }
        result = get_mfa_session('arn:aws:iam::123:mfa/user', '123456')
        self.assertEqual(result['AccessKeyId'], 'AKIA_TEMP')
        self.assertEqual(result['SecretAccessKey'], 'secret_temp')
        self.assertEqual(result['SessionToken'], 'token_temp')

    @patch('mfa_auth.boto3.client')
    def test_raises_on_invalid_token(self, mock_client_cls):
        mock_sts = MagicMock()
        mock_client_cls.return_value = mock_sts
        mock_sts.get_session_token.side_effect = ClientError(
            {'Error': {'Code': 'AccessDenied', 'Message': 'invalid token'}},
            'GetSessionToken'
        )
        with self.assertRaises(Exception) as ctx:
            get_mfa_session('arn:aws:iam::123:mfa/user', '000000')
        self.assertIn('Invalid MFA token', str(ctx.exception))


if __name__ == '__main__':
    unittest.main()
