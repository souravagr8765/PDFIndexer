import os
from pathlib import Path
from typing import List, Dict, Any
import json
from pdf_indexer.db import get_connection
from pdf_indexer.utils import logger

def build_html_index(folder_name: str, output_dir: str = "indexes"):
    logger.info(f"Building HTML index for {folder_name}")
    
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT topic_name, key_concepts, related_pages FROM topics WHERE folder_name = ?", (folder_name,))
        topics_rows = cursor.fetchall()
        
        if not topics_rows:
            logger.warning(f"No topics found for {folder_name}. Run LLM indexing first.")
            return

    html_content = [
        "<!DOCTYPE html>",
        "<html lang='en'>",
        "<head>",
        "    <meta charset='UTF-8'>",
        "    <meta name='viewport' content='width=device-width, initial-scale=1.0'>",
        f"    <title>Knowledge Index: {folder_name}</title>",
        "    <style>",
        "        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; line-height: 1.6; max-width: 900px; margin: 0 auto; padding: 2rem; color: #333; }",
        "        h1 { border-bottom: 2px solid #eee; padding-bottom: 0.5rem; }",
        "        .topic { background: #f8f9fa; border-left: 4px solid #0366d6; padding: 1.5rem; margin-bottom: 2rem; border-radius: 0 8px 8px 0; }",
        "        .topic h2 { margin-top: 0; color: #0366d6; }",
        "        .concept { font-weight: 600; margin-top: 1rem; color: #444; }",
        "        .related-pages { list-style-type: none; padding-left: 0; margin-top: 0.5rem; }",
        "        .related-pages li { margin-bottom: 0.5rem; padding: 0.6rem; background: #fff; border: 1px solid #ddd; border-radius: 4px; font-size: 0.95em; }",
        "        a { color: #0366d6; text-decoration: none; }",
        "        a:hover { text-decoration: underline; }",
        "    </style>",
        "</head>",
        "<body>",
        f"    <h1>📚 Knowledge Index: {folder_name}</h1>",
    ]

    for row in topics_rows:
        topic_name = row['topic_name']
        concepts = json.loads(row['key_concepts'])
        pages = json.loads(row['related_pages'])
        
        html_content.append(f"    <div class='topic'>")
        html_content.append(f"        <h2>{topic_name}</h2>")
        
        for concept in concepts:
            html_content.append(f"        <div class='concept'>🔹 {concept}</div>")
            if concept in pages:
                html_content.append("        <ul class='related-pages'>")
                for page_ref in pages[concept]:
                    html_content.append(f"            <li>📄 {page_ref}</li>")
                html_content.append("        </ul>")
                
        html_content.append("    </div>")

    html_content.extend([
        "</body>",
        "</html>"
    ])
    
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{folder_name}.html"
    
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(html_content))
        
    # rich markup logging
    logger.info(f"✅ [bold green]HTML Index generated[/bold green]: {out_path.absolute()}")
