"""
Menu - Interactive menu flow for navigating ECS resources.
"""

from typing import Optional
from rich.console import Console
from rich.prompt import Prompt

from ecs_client import ECSClient, AccessDeniedException, DEFAULT_REGION
from mfa_auth import create_authenticated_session
from ui_helpers import (
    select_from_list,
    display_error,
    display_info,
    display_success,
    print_header,
    confirm_action
)
from executor import execute_with_fallback
from log_viewer import view_container_logs

console = Console()


class ECSMenu:
    """Interactive menu for navigating ECS resources."""

    def __init__(self, region: str = DEFAULT_REGION):
        """Initialize the menu.

        Args:
            region: AWS region to use
        """
        self.region = region
        self.session = None
        try:
            self.client = ECSClient(region=region)
            # Test access — this will fail if MFA is required
            self.client.list_clusters()
            display_success(f"Connected to AWS ECS in region: {region}")
        except AccessDeniedException:
            display_info("Access denied — MFA authentication may be required.")
            self.session = create_authenticated_session(region)
            if not self.session:
                raise Exception("MFA authentication was cancelled. Cannot continue.")
            self.client = ECSClient(region=region, session=self.session)
            display_success(f"Connected to AWS ECS in region: {region} (MFA session)")
        except Exception as e:
            display_error(str(e))
            raise

    def select_cluster(self) -> Optional[str]:
        """Let user select a cluster.

        Returns:
            Selected cluster ARN or None
        """
        print_header("ECS Cluster Selection")

        try:
            clusters = self.client.list_clusters()

            if not clusters:
                display_error("No ECS clusters found in your account.")
                display_info("Create a cluster first using the AWS Console or CLI.")
                return None

            return select_from_list(
                items=clusters,
                title=f"Available Clusters ({len(clusters)} found)",
                allow_back=False
            )

        except Exception as e:
            display_error(str(e))
            return None

    def select_service(self, cluster: str) -> Optional[str]:
        """Let user select a service from a cluster.

        Args:
            cluster: Cluster ARN

        Returns:
            Selected service ARN or None
        """
        print_header("ECS Service Selection")

        try:
            services = self.client.list_services(cluster)

            if not services:
                display_error(f"No services found in cluster: {cluster.split('/')[-1]}")
                display_info("Deploy a service to this cluster first.")
                return None

            return select_from_list(
                items=services,
                title=f"Available Services ({len(services)} found)",
                allow_back=True
            )

        except Exception as e:
            display_error(str(e))
            return None

    def select_task(self, cluster: str, service: str) -> Optional[str]:
        """Let user select a task from a service.

        Args:
            cluster: Cluster ARN
            service: Service ARN

        Returns:
            Selected task ARN or None
        """
        print_header("ECS Task Selection")

        try:
            tasks = self.client.list_tasks(cluster, service)

            if not tasks:
                display_error(f"No running tasks found for service: {service.split('/')[-1]}")
                display_info("Wait for tasks to start or check the service status.")
                return None

            return select_from_list(
                items=tasks,
                title=f"Running Tasks ({len(tasks)} found)",
                allow_back=True
            )

        except Exception as e:
            display_error(str(e))
            return None

    def select_container(self, cluster: str, task: str) -> Optional[str]:
        """Let user select a container from a task.

        Args:
            cluster: Cluster ARN
            task: Task ARN

        Returns:
            Selected container name or None
        """
        print_header("Container Selection")

        try:
            containers = self.client.get_container_names(cluster, task)

            if not containers:
                display_error(f"No containers found in task: {task.split('/')[-1]}")
                return None

            if len(containers) == 1:
                display_info(f"Only one container found: {containers[0]}")
                display_success(f"Auto-selecting: {containers[0]}")
                return containers[0]

            return select_from_list(
                items=containers,
                title=f"Available Containers ({len(containers)} found)",
                allow_back=True,
                display_short_names=False
            )

        except Exception as e:
            display_error(str(e))
            return None

    def select_action(self, cluster: str, service: str, task: str, container: str) -> Optional[str]:
        """Let user select an action (shell access or view logs).

        Args:
            cluster: Cluster ARN
            service: Service ARN
            task: Task ARN
            container: Container name

        Returns:
            Action selected or None to go back
        """
        while True:
            print_header("Container Actions")
            display_info(f"Container: {container}")
            display_info(f"Task: {task.split('/')[-1]}")
            console.print()

            console.print("[bold cyan]Available Actions:[/bold cyan]")
            console.print("  [bold]1.[/bold] Open Shell (execute-command)")
            console.print("  [bold]2.[/bold] View Logs (CloudWatch Logs)")
            console.print("  [bold]0.[/bold] [yellow]← Back[/yellow]")
            console.print()

            try:
                choice = Prompt.ask(
                    "[bold]Select an action[/bold]",
                    choices=["0", "1", "2"],
                    default="1"
                )

                console.print()

                if choice == "0":
                    return None
                elif choice == "1":
                    # Open shell
                    print_header("Connecting to Container")
                    result = execute_with_fallback(cluster, task, container, session=self.session)

                    # Handle execute command not enabled error
                    if not result.success:
                        console.print()
                        if confirm_action(
                            "Execute command failed. Would you like to enable execute-command on this service and trigger a new deployment?\n"
                            "(This will trigger a new deployment and you'll need to wait for tasks to restart)",
                            default=True
                        ):
                            self._enable_execute_command_flow(cluster, service)

                    return "shell"
                elif choice == "2":
                    # View logs
                    self.view_logs_action(cluster, task, container)
                    return "logs"

            except KeyboardInterrupt:
                console.print("\n[yellow]Returning...[/yellow]")
                return None
            except Exception as e:
                display_error(f"Error: {str(e)}")
                return None

    def _enable_execute_command_flow(self, cluster: str, service: str) -> None:
        """Handle the flow to enable execute-command on a service.

        Args:
            cluster: Cluster ARN
            service: Service ARN
        """
        console.print()
        display_info("Enabling execute-command on the service...")

        try:
            self.client.enable_execute_command(cluster, service)
            console.print()
            display_success("Execute command has been enabled!")
            console.print()
            console.print("[bold yellow]A new deployment has been triggered.[/bold yellow]")
            console.print()
            console.print("Next steps:")
            console.print("  1. Wait for the new tasks to start (usually 1-3 minutes)")
            console.print("  2. Select a new task from the updated deployment")
            console.print("  3. Try opening a shell again")
            console.print()
            display_info("Note: The current task will be replaced. Select a new task after waiting.")
        except Exception as e:
            console.print()
            display_error(str(e))
            console.print()
            console.print("[dim]To enable execute-command manually, run:[/dim]")
            console.print(f"[dim]  aws ecs update-service --cluster {cluster.split('/')[-1]} "
                         f"--service {service.split('/')[-1]} --enable-execute-command --force-new-deployment[/dim]")

    def view_logs_action(self, cluster: str, task: str, container: str) -> None:
        """Handle the view logs action.

        Args:
            cluster: Cluster ARN
            task: Task ARN
            container: Container name
        """
        try:
            # Get log configuration from ECS task
            display_info("Retrieving log configuration...")
            log_config = self.client.get_log_configuration(cluster, task, container)

            if not log_config:
                console.print()
                display_warning(
                    "CloudWatch Logs is not configured for this container.\n\n"
                    "To enable logging, configure the 'awslogs' log driver in your task definition:\n"
                    "  1. Edit your task definition\n"
                    "  2. Add logConfiguration to the container definition:\n"
                    "     {\n"
                    "       \"logDriver\": \"awslogs\",\n"
                    "       \"options\": {\n"
                    "         \"awslogs-group\": \"/ecs/your-app\",\n"
                    "         \"awslogs-region\": \"your-region\",\n"
                    "         \"awslogs-stream-prefix\": \"ecs\"\n"
                    "       }\n"
                    "     }\n"
                    "  3. Create the log group in CloudWatch Logs\n"
                    "  4. Update your service to use the new task definition"
                )
                console.print()
                return

            log_driver = log_config.get('logDriver')
            if log_driver != 'awslogs':
                console.print()
                display_warning(
                    f"Unsupported log driver: {log_driver}\n\n"
                    f"This tool currently only supports the 'awslogs' driver.\n"
                    f"Your container is using: {log_driver}"
                )
                console.print()
                return

            # Extract log details
            log_group = log_config['logGroup']
            log_stream = log_config['logStream']
            log_region = log_config.get('region', self.region)

            display_success("Log configuration found!")
            console.print()

            # Open log viewer
            view_container_logs(
                log_group=log_group,
                log_stream=log_stream,
                container_name=container,
                region=log_region,
                session=self.session
            )

        except Exception as e:
            console.print()
            display_error(f"Failed to access logs: {str(e)}")
            console.print()
            display_info("Possible reasons:")
            console.print("  - Log stream may not exist yet (container hasn't logged anything)")
            console.print("  - Insufficient IAM permissions (logs:GetLogEvents, logs:DescribeLogStreams)")
            console.print("  - Log group doesn't exist in CloudWatch")
            console.print()

    def run(self):
        """Run the interactive menu flow."""
        print_header("AWS ECS Container Shell Access")
        display_info(f"Region: {self.region}")

        while True:
            # Step 1: Select cluster
            cluster = self.select_cluster()
            if not cluster:
                console.print("[yellow]No cluster selected. Exiting.[/yellow]")
                break

            # Step 2: Select service
            service = self.select_service(cluster)
            if not service:
                console.print("[yellow]Returning to cluster selection...[/yellow]")
                continue

            # Step 3: Select task
            task = self.select_task(cluster, service)
            if not task:
                console.print("[yellow]Returning to service selection...[/yellow]")
                continue

            # Step 4: Select container
            container = self.select_container(cluster, task)
            if not container:
                console.print("[yellow]Returning to task selection...[/yellow]")
                continue

            # Step 5: Action menu (Shell or Logs)
            action = self.select_action(cluster, service, task, container)
            if action is None:
                console.print("[yellow]Returning to container selection...[/yellow]")
                continue

            # After action completes, ask if user wants to continue
            console.print()
            if not confirm_action("Would you like to connect to another container?", default=True):
                console.print("[green]Goodbye![/green]")
                break

            console.print()


def run_menu(region: str = DEFAULT_REGION):
    """Entry point for running the menu.

    Args:
        region: AWS region to use
    """
    try:
        menu = ECSMenu(region=region)
        menu.run()
    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user.[/yellow]")
    except Exception as e:
        display_error(f"Fatal error: {str(e)}")
        raise
