#!/usr/bin/env python3
"""
Basic tests for the AWS ECS Container Management Tool.

This file contains simple import tests and basic unit tests.
For full integration tests, you would need actual AWS resources.
"""

import os
import sys
import unittest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime


class TestRegionResolution(unittest.TestCase):
    """Test that the default region honors AWS_DEFAULT_REGION env var."""

    def test_resolve_uses_env_var_when_set(self):
        from ecs_client import _resolve_default_region, FALLBACK_REGION
        with patch.dict(os.environ, {"AWS_DEFAULT_REGION": "us-east-1"}, clear=False):
            self.assertEqual(_resolve_default_region(), "us-east-1")
            self.assertNotEqual(_resolve_default_region(), FALLBACK_REGION)

    def test_resolve_falls_back_when_unset(self):
        from ecs_client import _resolve_default_region, FALLBACK_REGION
        env = {k: v for k, v in os.environ.items() if k != "AWS_DEFAULT_REGION"}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(_resolve_default_region(), FALLBACK_REGION)
            self.assertEqual(FALLBACK_REGION, "eu-west-3")

    def test_resolve_falls_back_when_empty(self):
        from ecs_client import _resolve_default_region, FALLBACK_REGION
        with patch.dict(os.environ, {"AWS_DEFAULT_REGION": ""}, clear=False):
            self.assertEqual(_resolve_default_region(), FALLBACK_REGION)


class TestImports(unittest.TestCase):
    """Test that all modules can be imported successfully."""

    def test_import_ecs_client(self):
        """Test ECS client import."""
        try:
            from ecs_client import ECSClient
            self.assertTrue(True)
        except ImportError as e:
            self.fail(f"Failed to import ECSClient: {e}")

    def test_import_logs_client(self):
        """Test Logs client import."""
        try:
            from logs_client import LogsClient
            self.assertTrue(True)
        except ImportError as e:
            self.fail(f"Failed to import LogsClient: {e}")

    def test_import_log_viewer(self):
        """Test Log viewer import."""
        try:
            from log_viewer import LogViewer
            self.assertTrue(True)
        except ImportError as e:
            self.fail(f"Failed to import LogViewer: {e}")

    def test_import_ui_helpers(self):
        """Test UI helpers import."""
        try:
            from ui_helpers import display_error, display_success
            self.assertTrue(True)
        except ImportError as e:
            self.fail(f"Failed to import UI helpers: {e}")

    def test_import_menu(self):
        """Test Menu import."""
        try:
            from menu import ECSMenu
            self.assertTrue(True)
        except ImportError as e:
            self.fail(f"Failed to import ECSMenu: {e}")


class TestECSClient(unittest.TestCase):
    """Test ECS client functionality."""

    def test_extract_short_name_with_slash(self):
        """Test extracting short name from ARN with slashes."""
        from ecs_client import ECSClient

        arn = "arn:aws:ecs:us-east-1:123456789:cluster/my-cluster"
        result = ECSClient.extract_short_name(arn)
        self.assertEqual(result, "my-cluster")

    def test_extract_short_name_without_slash(self):
        """Test extracting short name from string without slashes."""
        from ecs_client import ECSClient

        name = "my-cluster"
        result = ECSClient.extract_short_name(name)
        self.assertEqual(result, "my-cluster")

    def test_extract_short_name_task_arn(self):
        """Test extracting task ID from task ARN."""
        from ecs_client import ECSClient

        arn = "arn:aws:ecs:us-east-1:123456789:task/my-cluster/abc123def456"
        result = ECSClient.extract_short_name(arn)
        self.assertEqual(result, "abc123def456")


class TestLogsClient(unittest.TestCase):
    """Test Logs client functionality."""

    def test_format_timestamp(self):
        """Test timestamp formatting."""
        from logs_client import LogsClient

        # Test with a known timestamp (2025-01-15 12:00:00 UTC)
        timestamp_ms = 1736942400000
        result = LogsClient.format_timestamp(timestamp_ms)
        self.assertIn("2025-01-15", result)
        # Note: Time portion may vary based on local timezone

    def test_calculate_time_range_with_hours(self):
        """Test time range calculation with hours specified."""
        from logs_client import LogsClient

        start_ms, end_ms = LogsClient.calculate_time_range(hours=1)
        self.assertIsInstance(start_ms, int)
        self.assertIsInstance(end_ms, int)
        self.assertLess(start_ms, end_ms)
        # Should be approximately 1 hour apart (in milliseconds)
        diff_hours = (end_ms - start_ms) / (1000 * 60 * 60)
        self.assertAlmostEqual(diff_hours, 1.0, delta=0.1)

    def test_calculate_time_range_no_limit(self):
        """Test time range calculation without limit."""
        from logs_client import LogsClient

        start_ms, end_ms = LogsClient.calculate_time_range(hours=None)
        self.assertEqual(start_ms, 0)
        self.assertGreater(end_ms, 0)


class TestLogViewer(unittest.TestCase):
    """Test Log viewer functionality."""

    def test_get_message_style_error(self):
        """Test message styling for error logs."""
        from log_viewer import LogViewer

        style = LogViewer._get_message_style("ERROR: Something went wrong")
        self.assertEqual(style, "bold red")

    def test_get_message_style_warning(self):
        """Test message styling for warning logs."""
        from log_viewer import LogViewer

        style = LogViewer._get_message_style("WARNING: This is a warning")
        self.assertEqual(style, "yellow")

    def test_get_message_style_info(self):
        """Test message styling for info logs."""
        from log_viewer import LogViewer

        style = LogViewer._get_message_style("INFO: Application started")
        self.assertEqual(style, "green")

    def test_get_message_style_debug(self):
        """Test message styling for debug logs."""
        from log_viewer import LogViewer

        style = LogViewer._get_message_style("DEBUG: Detailed information")
        self.assertEqual(style, "dim")

    def test_get_message_style_default(self):
        """Test message styling for normal logs."""
        from log_viewer import LogViewer

        style = LogViewer._get_message_style("Just a normal log message")
        self.assertEqual(style, "white")


class TestExecutor(unittest.TestCase):
    """Test Executor functionality."""

    def test_import_executor_types(self):
        """Test that executor types can be imported."""
        from executor import (
            ExecuteCommandErrorType,
            ExecuteCommandResult,
            execute_with_fallback
        )
        self.assertTrue(True)

    def test_execute_command_result_default(self):
        """Test ExecuteCommandResult default values."""
        from executor import ExecuteCommandResult, ExecuteCommandErrorType

        result = ExecuteCommandResult(success=True)
        self.assertTrue(result.success)
        self.assertEqual(result.error_type, ExecuteCommandErrorType.NONE)
        self.assertEqual(result.error_message, "")

    def test_execute_command_result_with_error(self):
        """Test ExecuteCommandResult with error."""
        from executor import ExecuteCommandResult, ExecuteCommandErrorType

        result = ExecuteCommandResult(
            success=False,
            error_type=ExecuteCommandErrorType.EXECUTE_COMMAND_NOT_ENABLED,
            error_message="Execute command not enabled"
        )
        self.assertFalse(result.success)
        self.assertEqual(result.error_type, ExecuteCommandErrorType.EXECUTE_COMMAND_NOT_ENABLED)
        self.assertEqual(result.error_message, "Execute command not enabled")

    def test_parse_execute_command_error_not_enabled(self):
        """Test parsing 'execute command not enabled' error."""
        from executor import _parse_execute_command_error, ExecuteCommandErrorType

        stderr = (
            "An error occurred (InvalidParameterException) when calling the "
            "ExecuteCommand operation: The execute command failed because execute "
            "command was not enabled when the task was run"
        )
        result = _parse_execute_command_error(stderr)
        self.assertEqual(result, ExecuteCommandErrorType.EXECUTE_COMMAND_NOT_ENABLED)

    def test_parse_execute_command_error_access_denied(self):
        """Test parsing access denied error."""
        from executor import _parse_execute_command_error, ExecuteCommandErrorType

        stderr = "An error occurred (AccessDeniedException) when calling the ExecuteCommand operation"
        result = _parse_execute_command_error(stderr)
        self.assertEqual(result, ExecuteCommandErrorType.PERMISSION_DENIED)

    def test_parse_execute_command_error_other(self):
        """Test parsing unknown error."""
        from executor import _parse_execute_command_error, ExecuteCommandErrorType

        stderr = "Some other error occurred"
        result = _parse_execute_command_error(stderr)
        self.assertEqual(result, ExecuteCommandErrorType.OTHER)

    def test_parse_execute_command_error_empty(self):
        """Test parsing empty stderr."""
        from executor import _parse_execute_command_error, ExecuteCommandErrorType

        result = _parse_execute_command_error("")
        self.assertEqual(result, ExecuteCommandErrorType.OTHER)

    def test_parse_execute_command_error_none(self):
        """Test parsing None stderr."""
        from executor import _parse_execute_command_error, ExecuteCommandErrorType

        result = _parse_execute_command_error(None)
        self.assertEqual(result, ExecuteCommandErrorType.OTHER)


class TestMFASessionPropagation(unittest.TestCase):
    """Test that MFA session credentials are passed to subprocess."""

    def _make_mock_session(self, access_key='AKIATEST', secret_key='secrettest',
                           token='sessiontoken123', region='eu-west-3'):
        """Create a mock boto3.Session with frozen credentials."""
        mock_session = Mock()
        mock_session.region_name = region
        mock_frozen = Mock()
        mock_frozen.access_key = access_key
        mock_frozen.secret_key = secret_key
        mock_frozen.token = token
        mock_creds = Mock()
        mock_creds.get_frozen_credentials.return_value = mock_frozen
        mock_session.get_credentials.return_value = mock_creds
        return mock_session

    def test_build_env_with_session_sets_credentials(self):
        """Test that _build_env_with_session sets AWS env vars from session."""
        from executor import _build_env_with_session

        session = self._make_mock_session()
        env = _build_env_with_session(session)

        self.assertEqual(env['AWS_ACCESS_KEY_ID'], 'AKIATEST')
        self.assertEqual(env['AWS_SECRET_ACCESS_KEY'], 'secrettest')
        self.assertEqual(env['AWS_SESSION_TOKEN'], 'sessiontoken123')
        self.assertEqual(env['AWS_DEFAULT_REGION'], 'eu-west-3')

    def test_build_env_with_session_none_returns_none(self):
        """Test that _build_env_with_session returns None when session is None."""
        from executor import _build_env_with_session

        self.assertIsNone(_build_env_with_session(None))

    def test_build_env_with_session_no_token(self):
        """Test env when session has no token (non-MFA session)."""
        from executor import _build_env_with_session

        session = self._make_mock_session(token=None)
        env = _build_env_with_session(session)

        self.assertEqual(env['AWS_ACCESS_KEY_ID'], 'AKIATEST')
        self.assertNotIn('AWS_SESSION_TOKEN', env)

    def test_build_env_preserves_existing_env(self):
        """Test that existing environment variables are preserved."""
        from executor import _build_env_with_session
        import os

        session = self._make_mock_session()
        env = _build_env_with_session(session)

        # PATH should still be present from os.environ.copy()
        self.assertIn('PATH', env)

    @patch('executor.subprocess.run')
    def test_execute_command_passes_env_to_subprocess(self, mock_run):
        """Test that execute_command passes MFA env vars to subprocess.run."""
        from executor import execute_command

        mock_run.return_value = Mock(returncode=0)
        session = self._make_mock_session()

        execute_command('cluster', 'task', 'container', session=session)

        # Verify subprocess.run was called with env containing MFA creds
        call_kwargs = mock_run.call_args
        env = call_kwargs.kwargs.get('env') or call_kwargs[1].get('env')
        self.assertIsNotNone(env)
        self.assertEqual(env['AWS_ACCESS_KEY_ID'], 'AKIATEST')
        self.assertEqual(env['AWS_SECRET_ACCESS_KEY'], 'secrettest')
        self.assertEqual(env['AWS_SESSION_TOKEN'], 'sessiontoken123')

    @patch('executor.subprocess.run')
    def test_execute_command_no_session_passes_none_env(self, mock_run):
        """Test that execute_command without session passes env=None (inherits parent env)."""
        from executor import execute_command

        mock_run.return_value = Mock(returncode=0)

        execute_command('cluster', 'task', 'container', session=None)

        call_kwargs = mock_run.call_args
        env = call_kwargs.kwargs.get('env') or call_kwargs[1].get('env')
        self.assertIsNone(env)

    @patch('executor.execute_command')
    @patch('executor.verify_aws_cli', return_value=True)
    def test_execute_with_fallback_passes_session(self, mock_verify, mock_exec):
        """Test that execute_with_fallback forwards the session to execute_command."""
        from executor import execute_with_fallback, ExecuteCommandResult

        mock_exec.return_value = ExecuteCommandResult(success=True)
        session = self._make_mock_session()

        execute_with_fallback('cluster', 'task', 'container', session=session)

        mock_exec.assert_called_once_with('cluster', 'task', 'container',
                                          command='/bin/sh', session=session)


def run_tests():
    """Run all tests and display results."""
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Add test cases
    suite.addTests(loader.loadTestsFromTestCase(TestImports))
    suite.addTests(loader.loadTestsFromTestCase(TestECSClient))
    suite.addTests(loader.loadTestsFromTestCase(TestLogsClient))
    suite.addTests(loader.loadTestsFromTestCase(TestLogViewer))
    suite.addTests(loader.loadTestsFromTestCase(TestExecutor))
    suite.addTests(loader.loadTestsFromTestCase(TestMFASessionPropagation))

    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # Return exit code
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(run_tests())
