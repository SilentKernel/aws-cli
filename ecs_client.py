"""
ECS Client - Handles all AWS ECS API interactions using boto3.
"""

import os

import boto3
from typing import List, Dict, Optional
from botocore.exceptions import ClientError, NoCredentialsError, BotoCoreError

# AWS Region Configuration
# Resolved from the AWS_DEFAULT_REGION environment variable (typically loaded
# from a .env file by main.py), falling back to eu-west-3.
FALLBACK_REGION = "eu-west-3"


def _resolve_default_region() -> str:
    return os.environ.get("AWS_DEFAULT_REGION") or FALLBACK_REGION


DEFAULT_REGION = _resolve_default_region()


class AccessDeniedException(Exception):
    """Raised when an AWS API call is denied due to insufficient permissions."""
    pass


class ECSClient:
    """Wrapper around boto3 ECS client with error handling."""

    def __init__(self, region: str = DEFAULT_REGION, session: 'boto3.Session | None' = None):
        """Initialize the ECS client.

        Args:
            region: AWS region to use (default: eu-west-3)
            session: Optional boto3 Session (e.g. with MFA credentials)
        """
        try:
            if session:
                self.client = session.client('ecs', region_name=region)
            else:
                self.client = boto3.client('ecs', region_name=region)
            self.region = region
            self.session = session
        except NoCredentialsError:
            raise Exception(
                "AWS credentials not found. Please configure AWS CLI or set credentials."
            )
        except Exception as e:
            raise Exception(f"Failed to initialize ECS client: {str(e)}")

    def list_clusters(self) -> List[str]:
        """List all ECS cluster ARNs in the account.

        Returns:
            List of cluster ARNs

        Raises:
            Exception: If API call fails
        """
        try:
            response = self.client.list_clusters()
            clusters = response.get('clusterArns', [])

            # Handle pagination
            while 'nextToken' in response:
                response = self.client.list_clusters(nextToken=response['nextToken'])
                clusters.extend(response.get('clusterArns', []))

            return clusters
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'AccessDeniedException':
                raise AccessDeniedException("Access denied. Check your AWS permissions for ECS.")
            raise Exception(f"Failed to list clusters: {str(e)}")
        except BotoCoreError as e:
            raise Exception(f"AWS API error while listing clusters: {str(e)}")

    def list_services(self, cluster: str) -> List[str]:
        """List all services in a specific cluster.

        Args:
            cluster: Cluster ARN or name

        Returns:
            List of service ARNs

        Raises:
            Exception: If API call fails
        """
        try:
            response = self.client.list_services(cluster=cluster)
            services = response.get('serviceArns', [])

            # Handle pagination
            while 'nextToken' in response:
                response = self.client.list_services(
                    cluster=cluster,
                    nextToken=response['nextToken']
                )
                services.extend(response.get('serviceArns', []))

            return services
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'ClusterNotFoundException':
                raise Exception(f"Cluster not found: {cluster}")
            raise Exception(f"Failed to list services: {str(e)}")
        except BotoCoreError as e:
            raise Exception(f"AWS API error while listing services: {str(e)}")

    def list_tasks(self, cluster: str, service: str) -> List[str]:
        """List all RUNNING tasks for a specific service.

        Args:
            cluster: Cluster ARN or name
            service: Service ARN or name

        Returns:
            List of task ARNs

        Raises:
            Exception: If API call fails
        """
        try:
            response = self.client.list_tasks(
                cluster=cluster,
                serviceName=service,
                desiredStatus='RUNNING'
            )
            tasks = response.get('taskArns', [])

            # Handle pagination
            while 'nextToken' in response:
                response = self.client.list_tasks(
                    cluster=cluster,
                    serviceName=service,
                    desiredStatus='RUNNING',
                    nextToken=response['nextToken']
                )
                tasks.extend(response.get('taskArns', []))

            return tasks
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'ServiceNotFoundException':
                raise Exception(f"Service not found: {service}")
            raise Exception(f"Failed to list tasks: {str(e)}")
        except BotoCoreError as e:
            raise Exception(f"AWS API error while listing tasks: {str(e)}")

    def describe_task(self, cluster: str, task: str) -> Optional[Dict]:
        """Describe a specific task to get container information.

        Args:
            cluster: Cluster ARN or name
            task: Task ARN or ID

        Returns:
            Task description dictionary or None if not found

        Raises:
            Exception: If API call fails
        """
        try:
            response = self.client.describe_tasks(
                cluster=cluster,
                tasks=[task]
            )

            tasks = response.get('tasks', [])
            if not tasks:
                return None

            return tasks[0]
        except ClientError as e:
            raise Exception(f"Failed to describe task: {str(e)}")
        except BotoCoreError as e:
            raise Exception(f"AWS API error while describing task: {str(e)}")

    def get_container_names(self, cluster: str, task: str) -> List[str]:
        """Extract container names from a task.

        Args:
            cluster: Cluster ARN or name
            task: Task ARN or ID

        Returns:
            List of container names

        Raises:
            Exception: If API call fails or task not found
        """
        task_desc = self.describe_task(cluster, task)

        if not task_desc:
            raise Exception(f"Task not found: {task}")

        containers = task_desc.get('containers', [])
        if not containers:
            raise Exception(f"No containers found in task: {task}")

        return [container['name'] for container in containers]

    def describe_task_definition(self, task_definition: str) -> Optional[Dict]:
        """Describe a task definition to get container configurations.

        Args:
            task_definition: Task definition ARN or family:revision

        Returns:
            Task definition dictionary or None if not found

        Raises:
            Exception: If API call fails
        """
        try:
            response = self.client.describe_task_definition(
                taskDefinition=task_definition
            )
            return response.get('taskDefinition')
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'ClientException':
                return None
            raise Exception(f"Failed to describe task definition: {str(e)}")
        except BotoCoreError as e:
            raise Exception(f"AWS API error while describing task definition: {str(e)}")

    def get_log_configuration(
        self,
        cluster: str,
        task: str,
        container_name: str
    ) -> Optional[Dict]:
        """Get CloudWatch Logs configuration for a specific container.

        Args:
            cluster: Cluster ARN or name
            task: Task ARN or ID
            container_name: Name of the container

        Returns:
            Dictionary with log configuration:
            {
                'logDriver': 'awslogs',
                'logGroup': '/ecs/my-app',
                'logStreamPrefix': 'ecs',
                'region': 'us-east-1',
                'taskId': 'abc123...'
            }
            Returns None if logging is not configured or not using awslogs

        Raises:
            Exception: If API call fails
        """
        try:
            # First, get task details to find the task definition
            task_desc = self.describe_task(cluster, task)
            if not task_desc:
                raise Exception(f"Task not found: {task}")

            task_def_arn = task_desc.get('taskDefinitionArn')
            if not task_def_arn:
                raise Exception("Task definition ARN not found in task description")

            # Get the task definition details
            task_def = self.describe_task_definition(task_def_arn)
            if not task_def:
                raise Exception(f"Task definition not found: {task_def_arn}")

            # Find the specific container in the task definition
            containers = task_def.get('containerDefinitions', [])
            container_def = None
            for container in containers:
                if container.get('name') == container_name:
                    container_def = container
                    break

            if not container_def:
                raise Exception(
                    f"Container '{container_name}' not found in task definition"
                )

            # Extract log configuration
            log_config = container_def.get('logConfiguration')
            if not log_config:
                return None

            log_driver = log_config.get('logDriver')
            if log_driver != 'awslogs':
                # Only support awslogs driver for now
                return None

            options = log_config.get('options', {})
            log_group = options.get('awslogs-group')
            log_stream_prefix = options.get('awslogs-stream-prefix', 'ecs')
            log_region = options.get('awslogs-region', self.region)

            if not log_group:
                return None

            # Extract task ID from task ARN
            task_id = self.extract_short_name(task)

            # Construct the log stream name
            # Format: prefix/container-name/task-id
            log_stream = f"{log_stream_prefix}/{container_name}/{task_id}"

            return {
                'logDriver': log_driver,
                'logGroup': log_group,
                'logStreamPrefix': log_stream_prefix,
                'logStream': log_stream,
                'region': log_region,
                'taskId': task_id,
                'containerName': container_name
            }

        except ClientError as e:
            raise Exception(f"Failed to get log configuration: {str(e)}")
        except BotoCoreError as e:
            raise Exception(f"AWS API error while getting log configuration: {str(e)}")

    def enable_execute_command(self, cluster: str, service: str) -> bool:
        """Enable execute-command on a service and trigger a new deployment.

        Args:
            cluster: Cluster ARN or name
            service: Service ARN or name

        Returns:
            True if successful, False otherwise

        Raises:
            Exception: If API call fails
        """
        try:
            self.client.update_service(
                cluster=cluster,
                service=service,
                enableExecuteCommand=True,
                forceNewDeployment=True
            )
            return True
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'AccessDeniedException':
                raise Exception(
                    "Access denied. You need ecs:UpdateService permission to enable execute-command."
                )
            elif error_code == 'ServiceNotFoundException':
                raise Exception(f"Service not found: {service}")
            elif error_code == 'ClusterNotFoundException':
                raise Exception(f"Cluster not found: {cluster}")
            raise Exception(f"Failed to enable execute-command: {str(e)}")
        except BotoCoreError as e:
            raise Exception(f"AWS API error while enabling execute-command: {str(e)}")

    @staticmethod
    def extract_short_name(arn: str) -> str:
        """Extract the short name from an ARN.

        Args:
            arn: Full ARN string

        Returns:
            Short name (last part of ARN)
        """
        if '/' in arn:
            return arn.split('/')[-1]
        return arn
