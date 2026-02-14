"""
cli.py - Main CLI entry point
"""

import typer
from pathlib import Path
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
import asyncio

from .parser import SpecParser
from .scanner import CodeScanner
from .analyzer import DriftAnalyzer
from .copilot import CopilotOrchestrator
from .reporter import Reporter

app = typer.Typer(help="Spec Guard - Ensure your API matches your OpenAPI spec")
console = Console()


@app.command()
def analyze(
    spec: Path = typer.Option(..., "--spec", help="Path to OpenAPI spec file"),
    code: Path = typer.Option(..., "--code", help="Path to FastAPI code file"),
    verbose: bool = typer.Option(False, "--verbose", help="Show detailed output")
):
    """Analyze drift between OpenAPI spec and FastAPI implementation"""
    reporter = Reporter(verbose=verbose)

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:

            # Parse spec
            task = progress.add_task("Parsing OpenAPI spec...", total=None)
            parser = SpecParser()
            spec_data = parser.parse(str(spec))
            progress.update(task, description=f"✓ Parsed spec: {spec_data['info'].get('title', 'API')}")
            progress.stop_task(task)

            # Scan code
            task = progress.add_task("Scanning FastAPI code...", total=None)
            scanner = CodeScanner()
            implementation = scanner.scan(str(code))
            progress.update(task, description=f"✓ Found {len(implementation['routes'])} route handlers")
            progress.stop_task(task)

            # Analyze drift
            task = progress.add_task("Analyzing spec vs implementation...", total=None)
            analyzer = DriftAnalyzer()
            analysis = analyzer.analyze(spec_data, implementation)
            progress.update(task, description="✓ Analysis complete")
            progress.stop_task(task)

        # Report results
        reporter.report_analysis(analysis)

        # Exit with error code if issues found
        raise typer.Exit(code=1 if analysis['drifts'] else 0)

    except FileNotFoundError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(code=1)
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        raise typer.Exit(code=1)


@app.command()
def fix(
    spec: Path = typer.Option(..., "--spec", help="Path to OpenAPI spec file"),
    code: Path = typer.Option(..., "--code", help="Path to FastAPI code file"),
    verbose: bool = typer.Option(False, "--verbose", help="Show detailed Copilot interactions"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be fixed without applying changes")
):
    """Automatically fix detected drift issues using GitHub Copilot CLI"""
    reporter = Reporter(verbose=verbose)

    try:
        # Initial analysis
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("Running initial analysis...", total=None)

            parser = SpecParser()
            spec_data = parser.parse(str(spec))

            scanner = CodeScanner()
            implementation = scanner.scan(str(code))

            analyzer = DriftAnalyzer()
            before_analysis = analyzer.analyze(spec_data, implementation)

            progress.stop_task(task)

        if not before_analysis['drifts']:
            console.print("\n[green]✅ No drift detected! Nothing to fix.[/green]\n")
            return

        console.print(Panel.fit(
            "[bold cyan]🔧 Starting Auto-Fix Process[/bold cyan]",
            border_style="cyan"
        ))
        console.print(f"[dim]Found {len(before_analysis['drifts'])} issues to fix[/dim]\n")

        if dry_run:
            console.print("[yellow]🔍 DRY RUN MODE - No changes will be applied[/yellow]\n")

        # Fix each drift
        copilot = CopilotOrchestrator(max_retries=2, verbose=verbose)
        results = []

        for i, drift in enumerate(before_analysis['drifts']):
            reporter.report_fixing(drift, i, len(before_analysis['drifts']))

            if not dry_run:
                result = asyncio.run(copilot.fix_drift(drift, {'spec': spec_data, 'implementation': implementation}))
                results.append(result)
                reporter.report_fix_result(result, drift)

                if result['success']:
                    asyncio.run(copilot.apply_fix(str(code), result['fix'], drift))
            else:
                console.print("   [dim]└─ Would fix with Copilot[/dim]")

        if dry_run:
            return

        # Re-analyze after fixes
        console.print()
        afterSpinner = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        )
        with afterSpinner as progress:
            task = progress.add_task("Re-analyzing code after fixes...", total=None)
            after_implementation = scanner.scan(str(code))
            after_analysis = analyzer.analyze(spec_data, after_implementation)
            progress.stop_task(task)

        # Generate fix report
        fix_report = copilot.generate_report(results)
        reporter.report_fix_summary(fix_report, before_analysis, after_analysis)

        # Success message
        if after_analysis['compliance'] == 100:
            console.print(chalk.bold.green('\n🎉 SUCCESS! Implementation now matches spec perfectly.'))
        elif after_analysis['compliance'] > before_analysis['compliance']:
            console.print(f"\n✅ Improved compliance to {after_analysis['compliance']}%")

    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        raise typer.Exit(code=1)


@app.command()
def demo(
    verbose: bool = typer.Option(False, "--verbose", help="Show detailed output")
):
    """Run Spec Guard on example pet store API"""
    console.print(Panel.fit(
        "[bold cyan]🚀 Running Spec Guard Demo[/bold cyan]",
        border_style="cyan"
    ))

    spec_path = Path("examples/petstore_spec.yaml")
    code_path = Path("examples/petstore_bad.py")

    if not spec_path.exists() or not code_path.exists():
        console.print("[red]Error:[/red] Example files not found. Run from project root.")
        raise typer.Exit(code=1)

    # Run analyze
    console.print("\n[bold]Step 1: Analyze[/bold]\n")
    try:
        analyze(spec=spec_path, code=code_path, verbose=verbose)
    except typer.Exit:
        pass

    console.print("\n" + "─" * 60 + "\n")

    # Run fix
    console.print("[bold]Step 2: Fix (Dry Run)[/bold]\n")
    fix(spec=spec_path, code=code_path, verbose=verbose, dry_run=True)


if __name__ == "__main__":
    app()
