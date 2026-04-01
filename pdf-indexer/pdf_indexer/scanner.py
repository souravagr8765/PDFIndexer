import os
from pathlib import Path
from pdf_indexer.db import get_connection, upsert_pdf
from pdf_indexer.processor import process_pdf
from pdf_indexer.utils import logger
from rich.progress import Progress, SpinnerColumn, TextColumn

def document_is_unchanged(full_path: str, mtime: float) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT mtime FROM pdfs WHERE full_path = ?", (full_path,))
    row = cursor.fetchone()
    conn.close()
    return bool(row and row[0] >= mtime)

def scan_folders(folders: list[str], ocr_threshold: int = 400):
    for folder_path in folders:
        folder = Path(folder_path).expanduser().resolve()
        if not folder.exists() or not folder.is_dir():
            logger.warning(f"Folder not found or invalid: {folder_path}")
            continue
            
        logger.info(f"Scanning folder: {folder.name}")
        
        pdf_files = []
        for root, _, files in os.walk(folder):
            for file in files:
                if file.lower().endswith('.pdf'):
                    pdf_files.append(Path(root) / file)
                    
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            task = progress.add_task(f"Processing {folder.name}...", total=len(pdf_files))
            for pdf_path in pdf_files:
                progress.update(task, description=f"Processing {pdf_path.name}...", advance=1)
                _process_file(pdf_path, folder.name, ocr_threshold)

def _process_file(pdf_path: Path, folder_name: str, ocr_threshold: int):
    abs_path = str(pdf_path.absolute())
    mtime = pdf_path.stat().st_mtime
    
    if document_is_unchanged(abs_path, mtime):
        return
        
    try:
        result = process_pdf(abs_path)
    except Exception as e:
        logger.error(f"Cannot read PDF {pdf_path.name}: {e}")
        return
        
    text_length = len(result.get("full_text", ""))
    page_count = result.get("page_count", 0)
    used_ocr = result.get("used_ocr", False)
    
    upsert_pdf(
        filename=pdf_path.name,
        folder_path=folder_name,
        full_path=abs_path,
        mtime=mtime,
        page_count=page_count,
        text_length=text_length,
        used_ocr=used_ocr,
        extracted_text=result.get("full_text", "")
    )
