"""
Executor - Handles execution of AWS ECS execute-command.
"""

import os
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum
from typing import Optional
from rich.console import Console
import boto3

from ui_helpers import display_error, display_info, display_warning

console = Console()


class ExecuteCommandErrorType(Enum):
    """Types of errors that can occur when executing a command."""
    NONE = "none"
    EXECUTE_COMMAND_NOT_ENABLED = "execute_command_not_enabled"
    AWS_CLI_NOT_FOUND = "aws_cli_not_found"
    PERMISSION_DENIED = "permission_denied"
    OTHER = "other"


@dataclass
class ExecuteCommandResult:
    """Result of an execute command attempt."""
    success: bool
    error_type: ExecuteCommandErrorType = ExecuteCommandErrorType.NONE
    error_message: str = ""


def _build_env_with_session(session: Optional[boto3.Session]) -> Optional[dict]:
    """Build environment variables dict with AWS credentials from a boto3 session."""
    if session is None:
        return None
    creds = session.get_credentials()
    if creds is None:
        return None
    frozen = creds.get_frozen_credentials()
    env = os.environ.copy()
    env['AWS_ACCESS_KEY_ID'] = frozen.access_key
    env['AWS_SECRET_ACCESS_KEY'] = frozen.secret_key
    if frozen.token:
        env['AWS_SESSION_TOKEN'] = frozen.token
    region = session.region_name
    if region:
        env['AWS_DEFAULT_REGION'] = region
    return env


def execute_command(
    cluster: str,
    task: str,
    container: str,
    command: str = "/bin/sh",
    interactive: bool = True,
    session: Optional[boto3.Session] = None
) -> ExecuteCommandResult:
    """Execute a command in an ECS container using AWS CLI.

    Args:
        cluster: Cluster ARN or name
        task: Task ARN or ID
        container: Container name
        command: Command to run (default: /bin/sh)
        interactive: Whether to run in interactive mode

    Returns:
        ExecuteCommandResult with success status and error details
    """
    # Build the AWS CLI command
    aws_command = [
        "aws", "ecs", "execute-command",
        "--cluster", cluster,
        "--task", task,
        "--container", container,
        "--command", command
    ]

    if interactive:
        aws_command.append("--interactive")

    # Display what we're about to do
    display_info(f"Opening shell in container: {container}")
    console.print(f"[dim]Cluster: {cluster.split('/')[-1]}[/dim]")
    console.print(f"[dim]Task: {task.split('/')[-1]}[/dim]")
    console.print()

    display_warning("Press Ctrl+D or type 'exit' to close the shell")
    console.print()

    try:
        # Execute the command, capturing stderr to detect specific errors
        env = _build_env_with_session(session)
        result = subprocess.run(aws_command, stderr=subprocess.PIPE, text=True, env=env)

        # Check exit code
        if result.returncode == 0:
            console.print()
            console.print("[green]Shell session ended successfully.[/green]")
            return ExecuteCommandResult(success=True)
        else:
            console.print()
            display_error(f"Command failed with exit code {result.returncode}")

            # Parse stderr to detect specific error types
            stderr = result.stderr or ""
            error_type = _parse_execute_command_error(stderr)

            return ExecuteCommandResult(
                success=False,
                error_type=error_type,
                error_message=stderr
            )

    except FileNotFoundError:
        display_error(
            "AWS CLI not found. Please install the AWS CLI:\n"
            "  macOS: brew install awscli\n"
            "  Linux: pip install awscli\n"
            "  Windows: https://aws.amazon.com/cli/"
        )
        return ExecuteCommandResult(
            success=False,
            error_type=ExecuteCommandErrorType.AWS_CLI_NOT_FOUND,
            error_message="AWS CLI not found"
        )

    except KeyboardInterrupt:
        console.print("\n[yellow]Shell session interrupted.[/yellow]")
        return ExecuteCommandResult(success=False)

    except Exception as e:
        display_error(f"Unexpected error: {str(e)}")
        return ExecuteCommandResult(
            success=False,
            error_type=ExecuteCommandErrorType.OTHER,
            error_message=str(e)
        )


def _parse_execute_command_error(stderr: str) -> ExecuteCommandErrorType:
    """Parse stderr to determine the type of execute-command error.

    Args:
        stderr: The stderr output from the AWS CLI command

    Returns:
        The type of error detected
    """
    if not stderr:
        return ExecuteCommandErrorType.OTHER

    stderr_lower = stderr.lower()

    # Check for "execute command not enabled" error
    if "execute command was not enabled" in stderr_lower or \
       "execute command failed because execute command was not enabled" in stderr_lower:
        return ExecuteCommandErrorType.EXECUTE_COMMAND_NOT_ENABLED

    # Check for permission denied errors
    if "accessdenied" in stderr_lower or "access denied" in stderr_lower:
        return ExecuteCommandErrorType.PERMISSION_DENIED

    return ExecuteCommandErrorType.OTHER


def check_execute_command_enabled(cluster: str, task: str, container: str) -> bool:
    """Check if execute-command is enabled for the task.

    This is a best-effort check. The actual validation happens when running the command.

    Args:
        cluster: Cluster ARN or name
        task: Task ARN or ID
        container: Container name

    Returns:
        True (we don't actually check, just provide helpful info)
    """
    display_info("Attempting to connect to container...")
    console.print()
    console.print("[dim]Note: If this fails, ensure that:[/dim]")
    console.print("[dim]  1. The task has execute-command enabled[/dim]")
    console.print("[dim]  2. Your IAM role has ecs:ExecuteCommand permission[/dim]")
    console.print("[dim]  3. The container has the SSM agent running[/dim]")
    console.print()
    return True


def verify_aws_cli() -> bool:
    """Verify that AWS CLI is installed and configured.

    Returns:
        True if AWS CLI is available, False otherwise
    """
    try:
        result = subprocess.run(
            ["aws", "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
    except Exception:
        return False


def get_alternative_shells() -> list:
    """Get list of alternative shells to try if /bin/sh fails.

    Returns:
        List of shell paths to try
    """
    return [
        "/bin/sh",
        "/bin/bash",
        "/bin/ash",
        "/bin/zsh"
    ]


def execute_with_fallback(cluster: str, task: str, container: str, session: Optional[boto3.Session] = None) -> ExecuteCommandResult:
    """Try to execute command with fallback to different shells.

    Args:
        cluster: Cluster ARN or name
        task: Task ARN or ID
        container: Container name

    Returns:
        ExecuteCommandResult with success status and error details
    """
    # First verify AWS CLI is available
    if not verify_aws_cli():
        display_error("AWS CLI is not installed or not in PATH")
        return ExecuteCommandResult(
            success=False,
            error_type=ExecuteCommandErrorType.AWS_CLI_NOT_FOUND,
            error_message="AWS CLI is not installed or not in PATH"
        )

    # Check and provide helpful info
    check_execute_command_enabled(cluster, task, container)

    # Try primary shell
    result = execute_command(cluster, task, container, command="/bin/sh", session=session)

    if not result.success:
        console.print()
        display_warning("Failed to open /bin/sh")

        # Show specific guidance based on error type
        if result.error_type == ExecuteCommandErrorType.EXECUTE_COMMAND_NOT_ENABLED:
            console.print("[dim]Execute command is not enabled for this task.[/dim]")
        else:
            console.print("[dim]You may need to:[/dim]")
            console.print("[dim]  - Verify execute-command is enabled on the task definition[/dim]")
            console.print("[dim]  - Check your AWS permissions[/dim]")
            console.print("[dim]  - Ensure the container is running[/dim]")

    return result
