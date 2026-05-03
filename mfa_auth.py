"""
MFA Authentication - Handles AWS MFA session token acquisition.
"""

import boto3
from typing import Optional, Tuple
from botocore.exceptions import ClientError, BotoCoreError
from rich.console import Console
from rich.prompt import Prompt

console = Console()


def get_mfa_serial_number() -> Optional[str]:
    """Auto-detect the MFA device ARN for the current IAM user.

    Returns:
        MFA device serial number (ARN), or None if not found.

    Raises:
        Exception: If the API call fails for reasons other than access denied.
    """
    try:
        iam = boto3.client('iam')
        response = iam.list_mfa_devices()
        devices = response.get('MFADevices', [])
        if devices:
            return devices[0]['SerialNumber']
        return None
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'AccessDenied':
            # Force-MFA-Policy may block this call too
            return None
        raise Exception(f"Failed to list MFA devices: {e}")
    except BotoCoreError as e:
        raise Exception(f"AWS API error listing MFA devices: {e}")


def get_iam_username() -> Optional[str]:
    """Get the current IAM username.

    Returns:
        IAM username or None if unavailable.
    """
    try:
        sts = boto3.client('sts')
        identity = sts.get_caller_identity()
        arn = identity.get('Arn', '')
        # ARN format: arn:aws:iam::123456789012:user/username
        if ':user/' in arn:
            return arn.split(':user/')[-1]
        return None
    except Exception:
        return None


def get_mfa_session(serial_number: str, token_code: str, duration: int = 43200) -> dict:
    """Get temporary credentials using MFA.

    Args:
        serial_number: MFA device ARN
        token_code: 6-digit MFA token code
        duration: Session duration in seconds (default: 12 hours)

    Returns:
        Dictionary with AccessKeyId, SecretAccessKey, SessionToken

    Raises:
        Exception: If the STS call fails
    """
    try:
        sts = boto3.client('sts')
        response = sts.get_session_token(
            DurationSeconds=duration,
            SerialNumber=serial_number,
            TokenCode=token_code
        )
        creds = response['Credentials']
        return {
            'AccessKeyId': creds['AccessKeyId'],
            'SecretAccessKey': creds['SecretAccessKey'],
            'SessionToken': creds['SessionToken'],
        }
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'AccessDenied':
            raise Exception("Invalid MFA token code or MFA device ARN.")
        raise Exception(f"Failed to get session token: {e}")
    except BotoCoreError as e:
        raise Exception(f"AWS API error getting session token: {e}")


def create_authenticated_session(region: str) -> Optional[boto3.Session]:
    """Run the interactive MFA authentication flow.

    Detects the MFA device, prompts for the token code, and returns
    a boto3 Session with temporary MFA-authenticated credentials.

    Args:
        region: AWS region

    Returns:
        Authenticated boto3.Session, or None if the user cancels.
    """
    console.print()
    console.print("[bold yellow]MFA authentication required.[/bold yellow]")
    console.print("[dim]Your AWS account requires MFA for CLI access.[/dim]")
    console.print()

    # Try to auto-detect MFA device
    console.print("[dim]Detecting MFA device...[/dim]")
    serial_number = get_mfa_serial_number()

    if not serial_number:
        # Fallback: try to get username for a helpful link, then ask for ARN manually
        username = get_iam_username()
        if username:
            console.print(
                f"[dim]Could not auto-detect MFA device. "
                f"Check: https://us-east-1.console.aws.amazon.com/iam/home#/users/details/{username}?section=security_credentials[/dim]"
            )
        console.print()
        serial_number = Prompt.ask(
            "[bold]Enter your MFA device ARN[/bold] (e.g. arn:aws:iam::123456789012:mfa/username)"
        )
        if not serial_number or not serial_number.strip():
            console.print("[yellow]MFA authentication cancelled.[/yellow]")
            return None
        serial_number = serial_number.strip()
    else:
        console.print(f"[green]MFA device found:[/green] {serial_number}")
        # Show link to MFA page
        username = get_iam_username()
        if username:
            console.print(
                f"[dim]MFA page: https://us-east-1.console.aws.amazon.com/iam/home#/users/details/{username}?section=security_credentials[/dim]"
            )

    console.print()
    token_code = Prompt.ask("[bold]Enter your MFA token code[/bold]")
    if not token_code or not token_code.strip():
        console.print("[yellow]MFA authentication cancelled.[/yellow]")
        return None
    token_code = token_code.strip()

    try:
        console.print("[dim]Authenticating with MFA...[/dim]")
        creds = get_mfa_session(serial_number, token_code)
        session = boto3.Session(
            aws_access_key_id=creds['AccessKeyId'],
            aws_secret_access_key=creds['SecretAccessKey'],
            aws_session_token=creds['SessionToken'],
            region_name=region
        )
        console.print("[bold green]MFA authentication successful![/bold green]")
        console.print()
        return session
    except Exception as e:
        console.print(f"[bold red]MFA authentication failed:[/bold red] {e}")
        return None
