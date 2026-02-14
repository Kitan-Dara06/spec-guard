"""
reporter.py - Beautiful terminal output using Rich
"""

from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich.syntax import Syntax
from rich import box
from typing import Dict, List, Any

console = Console()


class Reporter:
    """Generate beautiful terminal reports"""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose

    def report_analysis(self, analysis: Dict):
        """Display drift analysis results beautifully"""
        console.print("\n")
        console.print(Panel.fit(
            "📊 [bold cyan]Spec Guard Analysis Report[/bold cyan]",
            border_style="cyan"
        ))

        # Summary
        self._display_summary(analysis['summary'], analysis['compliance'])

        # Compliance meter
        self._display_compliance_meter(analysis['compliance'])

        # Drift details
        if analysis['drifts']:
            console.print("\n[bold yellow]⚠️  Detected Issues:[/bold yellow]\n")
            self._display_drifts_table(analysis['drifts'])
        else:
            console.print("\n[bold green]✅ No drift detected! Implementation matches spec perfectly.[/bold green]\n")

    def _display_summary(self, summary: Dict, compliance: int):
        """Display summary statistics"""
        table = Table(show_header=False, box=box.SIMPLE)
        table.add_column("Metric", style="dim")
        table.add_column("Value")

        table.add_row("Spec Endpoints:", str(summary['total_endpoints']))
        table.add_row("Implemented:", str(summary['implemented']))
        table.add_row("Total Issues:", self._colorize_count(summary['issues']))
        table.add_row("Critical:", f"[red]{summary['critical']}[/red]")
        table.add_row("Warnings:", f"[yellow]{summary['warnings']}[/yellow]")
        table.add_row("Compliance:", self._colorize_compliance(compliance))

        console.print(table)

    def _display_compliance_meter(self, compliance: int):
        """Visual compliance meter"""
        width = 50
        filled = int((compliance / 100) * width)
        empty = width - filled

        bar = f"[green]{'█' * filled}[/green][dim]{'░' * empty}[/dim]"
        percentage = self._colorize_compliance(compliance)

        console.print(f"\n{bar} {percentage}\n")

    def _display_drifts_table(self, drifts: List[Dict]):
        """Display drifts in a beautiful table"""
        table = Table(show_header=True, header_style="bold")
        table.add_column("Type", style="cyan", width=25)
        table.add_column("Endpoint", style="magenta", width=25)
        table.add_column("Severity", width=12)
        table.add_column("Issue", width=50)

        for drift in drifts[:20]:  # Limit to 20
            table.add_row(
                self._format_type(drift['type']),
                drift['endpoint'],
                self._format_severity(drift['severity']),
                drift['message']
            )

        console.print(table)

        if len(drifts) > 20:
            console.print(f"\n[dim]... and {len(drifts) - 20} more issues[/dim]")

    def report_fixing(self, drift: Dict, index: int, total: int):
        """Report fix progress"""
        progress = f"[{index + 1}/{total}]"
        console.print(f"{progress} 🔧 [cyan]{drift['endpoint']}[/cyan]")
        console.print(f"   └─ {drift['message']}")

    def report_fix_result(self, result: Dict, drift: Dict):
        """Report individual fix result"""
        if result['success']:
            attempts = result['attempts']
            plural = 's' if attempts > 1 else ''
            console.print(f"   [green]✅ Fixed[/green] [dim]({attempts} attempt{plural})[/dim]")
        else:
            console.print(f"   [red]❌ Failed[/red] [dim]- {result.get('error', 'Unknown error')}[/dim]")

    def report_fix_summary(self, fix_report: Dict, before: Dict, after: Dict):
        """Display final fix summary with before/after comparison"""
        console.print("\n")
        console.print(Panel.fit(
            "🎉 [bold green]Fix Summary[/bold green]",
            border_style="green"
        ))

        # Fix stats
        table = Table(show_header=False, box=box.SIMPLE)
        table.add_column("Metric", style="dim")
        table.add_column("Value")

        table.add_row("Fixed:", f"[green]{fix_report['successful']}[/green]")
        table.add_row("Failed:", f"[red]{fix_report['failed']}[/red]")
        table.add_row("Total:", str(fix_report['total']))
        table.add_row("Avg Attempts:", str(fix_report['average_attempts']))

        console.print(table)

        # Before/After comparison
        console.print("\n[bold]Before → After[/bold]\n")

        comparison = Table(show_header=True, header_style="bold")
        comparison.add_column("Metric", width=20)
        comparison.add_column("Before", justify="center", width=15)
        comparison.add_column("After", justify="center", width=15)
        comparison.add_column("Change", justify="center", width=15)

        compliance_change = after['compliance'] - before['compliance']
        issues_change = before['summary']['issues'] - after['summary']['issues']

        comparison.add_row(
            "Compliance",
            self._colorize_compliance(before['compliance']),
            self._colorize_compliance(after['compliance']),
            self._colorize_change(compliance_change, positive_is_good=True)
        )
        comparison.add_row(
            "Issues",
            str(before['summary']['issues']),
            str(after['summary']['issues']),
            self._colorize_change(-issues_change, positive_is_good=True)
        )

        console.print(comparison)

    # Helper methods

    def _format_type(self, type_str: str) -> str:
        """Format drift type for display"""
        return type_str.replace('_', ' ').title()

    def _format_severity(self, severity: str) -> str:
        """Format severity with color"""
        colors = {
            'critical': '[red bold]CRITICAL[/red bold]',
            'warning': '[yellow]WARNING[/yellow]',
            'info': '[blue]INFO[/blue]'
        }
        return colors.get(severity, severity)

    def _colorize_count(self, count: int) -> str:
        """Colorize issue count"""
        if count == 0:
            return f"[green]{count}[/green]"
        elif count <= 3:
            return f"[yellow]{count}[/yellow]"
        return f"[red]{count}[/red]"

    def _colorize_compliance(self, compliance: int) -> str:
        """Colorize compliance percentage"""
        percent = f"{compliance}%"
        if compliance >= 90:
            return f"[green]{percent}[/green]"
        elif compliance >= 70:
            return f"[yellow]{percent}[/yellow]"
        return f"[red]{percent}[/red]"

    def _colorize_change(self, change: int, positive_is_good: bool = True) -> str:
        """Colorize change value"""
        if change == 0:
            return "[dim]±0[/dim]"

        sign = '+' if change > 0 else ''
        value = f"{sign}{change}"

        is_good = (positive_is_good and change > 0) or (not positive_is_good and change < 0)
        return f"[green]{value}[/green]" if is_good else f"[red]{value}[/red]"

    def display_help(self):
        """Display help message"""
        console.print(Panel.fit(
            "[bold cyan]📘 Spec Guard - API Spec Compliance Tool[/bold cyan]",
            border_style="cyan"
        ))

        console.print("""
[bold]USAGE:[/bold]
  spec-guard <command> [options]

[bold]COMMANDS:[/bold]
  analyze   Analyze drift between spec and implementation
  fix       Fix detected drift issues automatically
  report    Generate detailed compliance report

[bold]OPTIONS:[/bold]
  --spec <path>      Path to OpenAPI spec file
  --code <path>      Path to code implementation
  --verbose          Show detailed output
  --help             Show this help message

[bold]EXAMPLES:[/bold]
  spec-guard analyze --spec api.yaml --code app.py
  spec-guard fix --spec api.yaml --code app.py --verbose
        """)
