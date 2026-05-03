"""
CloudWatch Logs Client - Handles all AWS CloudWatch Logs API interactions.
"""

import boto3
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
from botocore.exceptions import ClientError, NoCredentialsError, BotoCoreError


class LogsClient:
    """Wrapper around boto3 CloudWatch Logs client with error handling."""

    def __init__(self, region: str, session: 'boto3.Session | None' = None):
        """Initialize the CloudWatch Logs client.

        Args:
            region: AWS region to use
            session: Optional boto3 Session (e.g. with MFA credentials)
        """
        try:
            if session:
                self.client = session.client('logs', region_name=region)
            else:
                self.client = boto3.client('logs', region_name=region)
            self.region = region
        except NoCredentialsError:
            raise Exception(
                "AWS credentials not found. Please configure AWS CLI or set credentials."
            )
        except Exception as e:
            raise Exception(f"Failed to initialize CloudWatch Logs client: {str(e)}")

    def get_log_events(
        self,
        log_group: str,
        log_stream: str,
        limit: int = 100,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
        next_token: Optional[str] = None
    ) -> Dict:
        """Retrieve log events from a specific log stream.

        Args:
            log_group: CloudWatch log group name
            log_stream: CloudWatch log stream name
            limit: Maximum number of log events to retrieve (default: 100)
            start_time: Start time in milliseconds since epoch (optional)
            end_time: End time in milliseconds since epoch (optional)
            next_token: Token for pagination (optional)

        Returns:
            Dictionary containing events and pagination token

        Raises:
            Exception: If API call fails
        """
        try:
            params = {
                'logGroupName': log_group,
                'logStreamName': log_stream,
                'limit': limit,
                'startFromHead': False  # Get most recent logs first
            }

            if start_time:
                params['startTime'] = start_time
            if end_time:
                params['endTime'] = end_time
            if next_token:
                params['nextToken'] = next_token

            response = self.client.get_log_events(**params)

            return {
                'events': response.get('events', []),
                'nextForwardToken': response.get('nextForwardToken'),
                'nextBackwardToken': response.get('nextBackwardToken')
            }

        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'ResourceNotFoundException':
                raise Exception(
                    f"Log group or stream not found.\n"
                    f"  Log group: {log_group}\n"
                    f"  Log stream: {log_stream}"
                )
            elif error_code == 'AccessDeniedException':
                raise Exception(
                    "Access denied. Ensure your IAM role has the following permissions:\n"
                    "  - logs:GetLogEvents\n"
                    "  - logs:DescribeLogStreams"
                )
            raise Exception(f"Failed to get log events: {str(e)}")
        except BotoCoreError as e:
            raise Exception(f"AWS API error while getting log events: {str(e)}")

    def filter_log_events(
        self,
        log_group: str,
        log_streams: Optional[List[str]] = None,
        filter_pattern: Optional[str] = None,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
        limit: int = 100
    ) -> List[Dict]:
        """Filter log events across one or more log streams.

        Args:
            log_group: CloudWatch log group name
            log_streams: List of log stream names (optional, searches all if None)
            filter_pattern: CloudWatch Logs filter pattern (optional)
            start_time: Start time in milliseconds since epoch (optional)
            end_time: End time in milliseconds since epoch (optional)
            limit: Maximum number of events to return

        Returns:
            List of matching log events

        Raises:
            Exception: If API call fails
        """
        try:
            params = {
                'logGroupName': log_group,
                'limit': limit
            }

            if log_streams:
                params['logStreamNames'] = log_streams
            if filter_pattern:
                params['filterPattern'] = filter_pattern
            if start_time:
                params['startTime'] = start_time
            if end_time:
                params['endTime'] = end_time

            response = self.client.filter_log_events(**params)
            events = response.get('events', [])

            # Handle pagination
            while 'nextToken' in response and len(events) < limit:
                params['nextToken'] = response['nextToken']
                response = self.client.filter_log_events(**params)
                events.extend(response.get('events', []))

            return events[:limit]

        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'ResourceNotFoundException':
                raise Exception(f"Log group not found: {log_group}")
            elif error_code == 'AccessDeniedException':
                raise Exception(
                    "Access denied. Ensure your IAM role has logs:FilterLogEvents permission."
                )
            raise Exception(f"Failed to filter log events: {str(e)}")
        except BotoCoreError as e:
            raise Exception(f"AWS API error while filtering log events: {str(e)}")

    def describe_log_streams(
        self,
        log_group: str,
        log_stream_prefix: Optional[str] = None,
        order_by: str = 'LastEventTime',
        limit: int = 50
    ) -> List[Dict]:
        """List log streams in a log group.

        Args:
            log_group: CloudWatch log group name
            log_stream_prefix: Filter streams by prefix (optional)
            order_by: Sort order ('LogStreamName' or 'LastEventTime')
            limit: Maximum number of streams to return

        Returns:
            List of log stream descriptions

        Raises:
            Exception: If API call fails
        """
        try:
            params = {
                'logGroupName': log_group,
                'orderBy': order_by,
                'descending': True,
                'limit': limit
            }

            if log_stream_prefix:
                params['logStreamNamePrefix'] = log_stream_prefix

            response = self.client.describe_log_streams(**params)
            return response.get('logStreams', [])

        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'ResourceNotFoundException':
                raise Exception(f"Log group not found: {log_group}")
            elif error_code == 'AccessDeniedException':
                raise Exception(
                    "Access denied. Ensure your IAM role has logs:DescribeLogStreams permission."
                )
            raise Exception(f"Failed to describe log streams: {str(e)}")
        except BotoCoreError as e:
            raise Exception(f"AWS API error while describing log streams: {str(e)}")

    def get_recent_logs(
        self,
        log_group: str,
        log_stream: str,
        limit: int = 100,
        hours: int = 24
    ) -> List[Dict]:
        """Get recent log events from the last N hours.

        Args:
            log_group: CloudWatch log group name
            log_stream: CloudWatch log stream name
            limit: Maximum number of events to retrieve
            hours: Number of hours to look back (default: 24)

        Returns:
            List of log events

        Raises:
            Exception: If API call fails
        """
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)

        start_ms = int(start_time.timestamp() * 1000)
        end_ms = int(end_time.timestamp() * 1000)

        result = self.get_log_events(
            log_group=log_group,
            log_stream=log_stream,
            limit=limit,
            start_time=start_ms,
            end_time=end_ms
        )

        return result['events']

    def find_latest_log_stream(
        self,
        log_group: str,
        log_stream_prefix: Optional[str] = None
    ) -> Optional[str]:
        """Find the most recent log stream in a log group.

        Args:
            log_group: CloudWatch log group name
            log_stream_prefix: Filter streams by prefix (optional)

        Returns:
            Name of the most recent log stream, or None if no streams found

        Raises:
            Exception: If API call fails
        """
        streams = self.describe_log_streams(
            log_group=log_group,
            log_stream_prefix=log_stream_prefix,
            order_by='LastEventTime',
            limit=1
        )

        if streams:
            return streams[0]['logStreamName']
        return None

    @staticmethod
    def format_timestamp(timestamp_ms: int) -> str:
        """Format a timestamp in milliseconds to a readable string.

        Args:
            timestamp_ms: Timestamp in milliseconds since epoch

        Returns:
            Formatted timestamp string
        """
        dt = datetime.fromtimestamp(timestamp_ms / 1000.0)
        return dt.strftime('%Y-%m-%d %H:%M:%S')

    @staticmethod
    def calculate_time_range(hours: Optional[int] = None) -> Tuple[int, int]:
        """Calculate start and end time in milliseconds.

        Args:
            hours: Number of hours to look back (None = no limit)

        Returns:
            Tuple of (start_time_ms, end_time_ms)
        """
        end_time = datetime.utcnow()
        end_ms = int(end_time.timestamp() * 1000)

        if hours:
            start_time = end_time - timedelta(hours=hours)
            start_ms = int(start_time.timestamp() * 1000)
        else:
            start_ms = 0

        return start_ms, end_ms
