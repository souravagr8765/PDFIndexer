import typer
import json
import os
from typing import Optional
from pathlib import Path
from rich.console import Console
from rich.table import Table

from pdf_indexer.config import config, CONFIG_PATH
from pdf_indexer.db import init_db, get_connection, search_pdfs
from pdf_indexer.scanner import scan_folders
from pdf_indexer.indexer import generate_html_index
from pdf_indexer.utils import logger

app = typer.Typer(help="PDF Indexer CLI Tool", rich_markup_mode="rich")
console = Console()

@app.command("init")
def init_cmd():
    """Create config.json and initialize the database."""
    init_db()
    
    if not CONFIG_PATH.exists():
        data = {
            "folders": [],
            "default_model": "qwen/qwen3.6-plus-preview:free",
            "ocr_lang": "eng",
            "min_text_length_for_ocr": 400
        }
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        console.print("[bold green]Created new config.json.[/bold green]")
    else:
        console.print("[bold yellow]config.json already exists.[/bold yellow]")
        
    console.print("[bold green]Database initialized successfully.[/bold green]")

@app.command("add-folder")
def add_folder_cmd(folder_path: str = typer.Argument(..., help="Directory path to watch (absolute or relative).")):
    """Add a watched folder to the indexer configuration."""
    path = Path(folder_path).resolve()
    if not path.exists() or not path.is_dir():
        console.print(f"[bold red]Error:[/bold red] '{path}' is not a valid directory.")
        raise typer.Exit(1)
    
    str_path = str(path)
    if str_path not in config.watched_folders:
        config.watched_folders.append(str_path)
        
        data = {}
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                try: 
                    data = json.load(f)
                except:
                    pass
        data["folders"] = config.watched_folders
        
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        console.print(f"[bold green]Added folder:[/bold green] {path}")
    else:
        console.print(f"[bold yellow]Folder already watched:[/bold yellow] {path}")

@app.command("scan")
def scan_cmd(folder: Optional[str] = typer.Argument(None, help="Specific folder to scan (scans all if omitted)")):
    """Process all new/changed PDFs in folder(s) and extract text to DB."""
    folders_to_scan = config.watched_folders
    if folder:
        path = str(Path(folder).resolve())
        folders_to_scan = [path]
    
    if not folders_to_scan:
        console.print("[bold red]No folders to scan. Use `add-folder` first.[/bold red]")
        raise typer.Exit(1)
        
    init_db()
    console.print(f"[bold blue]Starting scan...[/bold blue]")
    scan_folders(folders_to_scan, ocr_threshold=config.min_text_length_for_ocr)
    
    console.print("[bold green]Scan complete![/bold green]")

@app.command("index")
def index_cmd(folder: Optional[str] = typer.Argument(None, help="Specific folder to index (indexes all if omitted)")):
    """Generate or regenerate HTML standalone index for a folder."""
    folders_to_index = config.watched_folders
    if folder:
        path = str(Path(folder).resolve())
        folders_to_index = [path]
        
    if not folders_to_index:
        console.print("[bold red]No folders to index.[/bold red]")
        raise typer.Exit(1)

    # Need load_dotenv if not loaded via config, but config.py loads it
    import os
    openrouter_config = {
        "api_key": os.getenv("OPENROUTER_API_KEY"),
        "model": os.getenv("LLM_MODEL", config.default_model)
    }

    conn = get_connection()
    for f_path in folders_to_index:
        folder_name = Path(f_path).name
        console.print(f"[bold cyan]Generating HTML index for folder:[/bold cyan] {folder_name}")
        generate_html_index(f_path, conn, openrouter_config)
    conn.close()
    
    console.print("[bold green]Indexing complete![/bold green]")

@app.command("list")
def list_cmd():
    """Show all watched folders and their database statistics."""
    table = Table(title="🗂️ Watched Folders & Stats", header_style="bold magenta", border_style="blue")
    table.add_column("Folder Path", style="cyan")
    table.add_column("PDF Count", justify="right", style="green")
    table.add_column("Total Pages", justify="right", style="yellow")
    
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT folder_path, COUNT(id), SUM(page_count)
            FROM pdfs
            GROUP BY folder_path
        """)
        stats = {row[0]: (row[1], row[2] or 0) for row in cursor.fetchall()}
    except Exception:
        stats = {}
    conn.close()
    
    if not config.watched_folders:
        console.print("[dim]No folders configured.[/dim]")
        return
        
    total_docs = 0
    total_pages = 0
    
    for f in config.watched_folders:
        name = Path(f).name
        docs, pages = stats.get(name, (0, 0))
        table.add_row(f, str(docs), str(pages))
        total_docs += docs
        total_pages += pages
        
    table.add_section()
    table.add_row("[bold]TOTAL[/bold]", f"[bold green]{total_docs}[/bold green]", f"[bold yellow]{total_pages}[/bold yellow]")
    
    console.print(table)

@app.command("search")
def search_cmd(query: str = typer.Argument(..., help="Search term to query across PDF contents.")):
    """Simple full-text search across the extracted PDF texts in the database."""
    console.print(f"[bold blue]Searching for:[/bold blue] '{query}'\n")
    
    try:
        results = search_pdfs(query)
    except Exception as e:
        console.print(f"[bold red]Failed to execute search:[/bold red] {str(e)}")
        return
    
    if not results:
        console.print("[bold yellow]No results found.[/bold yellow]")
        return
        
    table = Table(title=f"Search Results for '{query}'", header_style="bold magenta")
    table.add_column("File", style="cyan", no_wrap=True)
    table.add_column("Snippet", style="white")
    
    for r in results:
        snippet = r.get('snippet', '').replace('<b>', '[bold yellow]').replace('</b>', '[/bold yellow]')
        table.add_row(r.get('filename'), snippet.replace('\\n', ' '))
        
    console.print(table)

if __name__ == "__main__":
    app()
