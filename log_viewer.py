"""
Log Viewer - Interactive log viewing and display functionality.
"""

import time
from typing import List, Dict, Optional
from datetime import datetime
from rich.console import Console
from rich.table import Table
from rich.live import Live
from rich.prompt import Prompt

from logs_client import LogsClient
from ui_helpers import (
    display_error,
    display_info,
    display_success,
    display_warning,
    print_header,
    confirm_action
)

console = Console()


class LogViewer:
    """Interactive log viewer for CloudWatch Logs."""

    def __init__(self, logs_client: LogsClient):
        """Initialize the log viewer.

        Args:
            logs_client: Initialized LogsClient instance
        """
        self.logs_client = logs_client

    def display_logs(
        self,
        events: List[Dict],
        title: str = "Container Logs",
        show_stream: bool = False
    ) -> None:
        """Display log events in a formatted table.

        Args:
            events: List of log event dictionaries
            title: Title for the log display
            show_stream: Whether to show log stream name (for filtered logs)
        """
        if not events:
            display_warning("No log entries found")
            return

        console.print()
        console.print(f"[bold cyan]{title}[/bold cyan]")
        console.print(f"[dim]Total entries: {len(events)}[/dim]")
        console.print()

        # Create table
        table = Table(show_header=True, header_style="bold magenta", show_lines=False)
        table.add_column("Timestamp", style="cyan", width=20)
        if show_stream:
            table.add_column("Stream", style="dim", width=30, overflow="fold")
        table.add_column("Message", style="white", overflow="fold")

        # Add log entries
        for event in events:
            timestamp = event.get('timestamp', 0)
            message = event.get('message', '').rstrip()

            # Format timestamp
            formatted_time = LogsClient.format_timestamp(timestamp)

            # Color code based on log level indicators
            message_style = self._get_message_style(message)

            if show_stream:
                stream_name = event.get('logStreamName', 'unknown')
                # Shorten stream name for display
                short_stream = stream_name.split('/')[-1] if '/' in stream_name else stream_name
                table.add_row(formatted_time, short_stream, f"[{message_style}]{message}[/{message_style}]")
            else:
                table.add_row(formatted_time, f"[{message_style}]{message}[/{message_style}]")

        console.print(table)
        console.print()

    @staticmethod
    def _get_message_style(message: str) -> str:
        """Determine the style for a log message based on content.

        Args:
            message: Log message text

        Returns:
            Rich style name
        """
        message_lower = message.lower()

        if any(keyword in message_lower for keyword in ['error', 'exception', 'fatal', 'critical']):
            return "bold red"
        elif any(keyword in message_lower for keyword in ['warn', 'warning']):
            return "yellow"
        elif any(keyword in message_lower for keyword in ['debug', 'trace']):
            return "dim"
        elif any(keyword in message_lower for keyword in ['info', 'success']):
            return "green"
        else:
            return "white"

    def view_recent_logs(
        self,
        log_group: str,
        log_stream: str,
        limit: int = 100,
        hours: int = 24
    ) -> bool:
        """View recent logs from the last N hours.

        Args:
            log_group: CloudWatch log group name
            log_stream: CloudWatch log stream name
            limit: Maximum number of log entries to retrieve
            hours: Number of hours to look back

        Returns:
            True if logs were displayed successfully
        """
        try:
            display_info(f"Fetching logs from the last {hours} hour(s)...")

            events = self.logs_client.get_recent_logs(
                log_group=log_group,
                log_stream=log_stream,
                limit=limit,
                hours=hours
            )

            if not events:
                display_warning(
                    f"No logs found in the last {hours} hour(s).\n"
                    "The container may not have produced any logs in this time period."
                )
                return False

            self.display_logs(
                events=events,
                title=f"Recent Logs (last {hours}h, max {limit} entries)"
            )
            return True

        except Exception as e:
            display_error(f"Failed to retrieve logs: {str(e)}")
            return False

    def tail_logs(
        self,
        log_group: str,
        log_stream: str,
        refresh_interval: int = 2
    ) -> None:
        """Tail logs in real-time (polling mode).

        Args:
            log_group: CloudWatch log group name
            log_stream: CloudWatch log stream name
            refresh_interval: Seconds between polls (default: 2)
        """
        print_header("Tailing Logs (Real-time)")
        display_info(f"Log Group: {log_group}")
        display_info(f"Log Stream: {log_stream}")
        display_info(f"Refresh interval: {refresh_interval}s")
        console.print()
        display_warning("Press Ctrl+C to stop tailing")
        console.print()

        # Keep track of the last token to avoid duplicates
        next_token = None
        displayed_count = 0

        try:
            while True:
                try:
                    # Get new log events
                    result = self.logs_client.get_log_events(
                        log_group=log_group,
                        log_stream=log_stream,
                        limit=100,
                        next_token=next_token
                    )

                    events = result.get('events', [])
                    new_token = result.get('nextForwardToken')

                    # Display new events
                    if events:
                        for event in events:
                            timestamp = event.get('timestamp', 0)
                            message = event.get('message', '').rstrip()
                            formatted_time = LogsClient.format_timestamp(timestamp)

                            # Color code the message
                            style = self._get_message_style(message)
                            console.print(f"[cyan]{formatted_time}[/cyan] [{style}]{message}[/{style}]")
                            displayed_count += 1

                    # Update token for next iteration
                    # Only update if we got a different token
                    if new_token != next_token:
                        next_token = new_token
                    else:
                        # No new events, wait before next poll
                        time.sleep(refresh_interval)

                except Exception as e:
                    display_error(f"Error while tailing logs: {str(e)}")
                    time.sleep(refresh_interval)

        except KeyboardInterrupt:
            console.print()
            console.print()
            display_success(f"Stopped tailing. Displayed {displayed_count} log entries.")

    def filter_logs(
        self,
        log_group: str,
        log_stream: str,
        pattern: str,
        hours: int = 24,
        limit: int = 100
    ) -> bool:
        """Filter logs by a search pattern.

        Args:
            log_group: CloudWatch log group name
            log_stream: CloudWatch log stream name
            pattern: Search pattern/keyword
            hours: Number of hours to search back
            limit: Maximum number of results

        Returns:
            True if matching logs were found
        """
        try:
            display_info(f"Searching for: '{pattern}'")
            display_info(f"Time range: Last {hours} hour(s)")
            console.print()

            # Calculate time range
            start_ms, end_ms = LogsClient.calculate_time_range(hours)

            # Filter logs
            events = self.logs_client.filter_log_events(
                log_group=log_group,
                log_streams=[log_stream],
                filter_pattern=pattern,
                start_time=start_ms,
                end_time=end_ms,
                limit=limit
            )

            if not events:
                display_warning(f"No logs matching '{pattern}' found in the last {hours} hour(s)")
                return False

            self.display_logs(
                events=events,
                title=f"Filtered Logs (pattern: '{pattern}')",
                show_stream=False
            )
            return True

        except Exception as e:
            display_error(f"Failed to filter logs: {str(e)}")
            return False

    def interactive_log_viewer(
        self,
        log_group: str,
        log_stream: str,
        container_name: str
    ) -> None:
        """Interactive menu for viewing logs.

        Args:
            log_group: CloudWatch log group name
            log_stream: CloudWatch log stream name
            container_name: Container name for display
        """
        while True:
            print_header(f"Log Viewer - {container_name}")
            display_info(f"Log Group: {log_group}")
            display_info(f"Log Stream: {log_stream}")
            console.print()

            # Display menu options
            console.print("[bold cyan]Log Viewing Options:[/bold cyan]")
            console.print("  [bold]1.[/bold] View recent logs (last 1 hour)")
            console.print("  [bold]2.[/bold] View recent logs (last 6 hours)")
            console.print("  [bold]3.[/bold] View recent logs (last 24 hours)")
            console.print("  [bold]4.[/bold] Tail logs (real-time)")
            console.print("  [bold]5.[/bold] Filter logs by keyword")
            console.print("  [bold]0.[/bold] [yellow]← Back[/yellow]")
            console.print()

            try:
                choice = Prompt.ask(
                    "[bold]Select an option[/bold]",
                    choices=["0", "1", "2", "3", "4", "5"],
                    default="1"
                )

                console.print()

                if choice == "0":
                    break
                elif choice == "1":
                    self.view_recent_logs(log_group, log_stream, limit=100, hours=1)
                elif choice == "2":
                    self.view_recent_logs(log_group, log_stream, limit=200, hours=6)
                elif choice == "3":
                    self.view_recent_logs(log_group, log_stream, limit=500, hours=24)
                elif choice == "4":
                    self.tail_logs(log_group, log_stream)
                elif choice == "5":
                    keyword = Prompt.ask("[bold]Enter search keyword/pattern[/bold]")
                    if keyword:
                        self.filter_logs(log_group, log_stream, keyword, hours=24, limit=200)

                console.print()

                # Ask if user wants to continue
                if choice != "0" and choice != "4":  # Don't ask after tail or back
                    if not confirm_action("View more logs?", default=True):
                        break

            except KeyboardInterrupt:
                console.print("\n[yellow]Returning to previous menu...[/yellow]")
                break
            except Exception as e:
                display_error(f"Unexpected error: {str(e)}")
                break


def view_container_logs(
    log_group: str,
    log_stream: str,
    container_name: str,
    region: str,
    session: 'boto3.Session | None' = None
) -> None:
    """Main entry point for viewing container logs.

    Args:
        log_group: CloudWatch log group name
        log_stream: CloudWatch log stream name
        container_name: Container name for display
        region: AWS region
        session: Optional boto3 Session (e.g. with MFA credentials)
    """
    try:
        logs_client = LogsClient(region=region, session=session)
        viewer = LogViewer(logs_client=logs_client)
        viewer.interactive_log_viewer(log_group, log_stream, container_name)
    except Exception as e:
        display_error(f"Failed to initialize log viewer: {str(e)}")
