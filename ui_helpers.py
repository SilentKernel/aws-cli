"""
Selectors - Interactive menu functions for choosing from lists.
"""

from typing import List, Optional
from rich.console import Console
from rich.prompt import Prompt
from rich.table import Table

console = Console()


def select_from_list(
    items: List[str],
    title: str,
    allow_back: bool = True,
    display_short_names: bool = True
) -> Optional[str]:
    """Display a numbered list and let user select an item.

    Args:
        items: List of items to choose from
        title: Title to display above the list
        allow_back: Whether to show a "back" option
        display_short_names: Whether to display shortened names for ARNs

    Returns:
        Selected item or None if user chose to go back
    """
    if not items:
        console.print(f"[yellow]No items found for {title.lower()}.[/yellow]")
        return None

    console.print()
    console.print(f"[bold cyan]{title}[/bold cyan]")
    console.print()

    # Create a table for better display
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("#", style="dim", width=6)
    table.add_column("Name", style="green")
    if display_short_names and any('/' in item for item in items):
        table.add_column("Full ARN", style="dim")

    for idx, item in enumerate(items, 1):
        if display_short_names and '/' in item:
            short_name = item.split('/')[-1]
            table.add_row(str(idx), short_name, item)
        else:
            table.add_row(str(idx), item)

    if allow_back:
        table.add_row("0", "[yellow]← Back[/yellow]", "")

    console.print(table)
    console.print()

    # Get user selection
    while True:
        try:
            choice = Prompt.ask(
                "[bold]Select an option[/bold]",
                default="1"
            )

            choice_num = int(choice)

            if allow_back and choice_num == 0:
                return None

            if 1 <= choice_num <= len(items):
                selected = items[choice_num - 1]
                if display_short_names and '/' in selected:
                    console.print(f"[green]✓[/green] Selected: {selected.split('/')[-1]}")
                else:
                    console.print(f"[green]✓[/green] Selected: {selected}")
                return selected
            else:
                console.print(f"[red]Invalid choice. Please enter a number between 0 and {len(items)}.[/red]")

        except ValueError:
            console.print("[red]Invalid input. Please enter a number.[/red]")
        except KeyboardInterrupt:
            console.print("\n[yellow]Operation cancelled.[/yellow]")
            return None


def display_error(message: str):
    """Display an error message in red.

    Args:
        message: Error message to display
    """
    console.print(f"[bold red]Error:[/bold red] {message}")


def display_success(message: str):
    """Display a success message in green.

    Args:
        message: Success message to display
    """
    console.print(f"[bold green]✓[/bold green] {message}")


def display_info(message: str):
    """Display an info message in blue.

    Args:
        message: Info message to display
    """
    console.print(f"[bold blue]ℹ[/bold blue] {message}")


def display_warning(message: str):
    """Display a warning message in yellow.

    Args:
        message: Warning message to display
    """
    console.print(f"[bold yellow]⚠[/bold yellow] {message}")


def confirm_action(message: str, default: bool = True) -> bool:
    """Ask user to confirm an action.

    Args:
        message: Confirmation message
        default: Default choice

    Returns:
        True if user confirms, False otherwise
    """
    try:
        choice = Prompt.ask(
            f"[bold]{message}[/bold]",
            choices=["y", "n"],
            default="y" if default else "n"
        )
        return choice.lower() == "y"
    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled.[/yellow]")
        return False


def clear_screen():
    """Clear the console screen."""
    console.clear()


def print_header(text: str):
    """Print a stylized header.

    Args:
        text: Header text to display
    """
    console.print()
    console.print(f"[bold cyan]{'=' * 60}[/bold cyan]")
    console.print(f"[bold cyan]{text.center(60)}[/bold cyan]")
    console.print(f"[bold cyan]{'=' * 60}[/bold cyan]")
    console.print()
