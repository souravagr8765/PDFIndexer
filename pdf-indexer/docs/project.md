# pdf-indexer

## Project Overview
**pdf-indexer** is a manual CLI tool built in Python. Its primary purpose is to traverse user-configured folders containing PDF files, extract text using pypdf (with a Tesseract OCR fallback for empty/scanned pages), and generate metadata. It then leverages an OpenRouter LLM endpoint to generate hierarchical topics and key concepts, and outputs a single HTML index file per folder acting as a smart book-style Table of Contents.
*Note: In Android Termux environments (like `termux-pacman` glibc forks), the built-in SQLite may lack `libsqlite3.so`. The project resolves this by falling back to the standalone `pysqlite3-binary` package, preventing the need for system-level dependencies.*

## System Architecture

The application is structured as a monolithic Termux-compatible Python CLI tool.

- **`main.py`**: The entry point, importing typer CLI commands.
- **`config.json`**: Provides target folders to process.
- **`knowledge.db`**: Local SQLite database storing extracted text, metadata, and generated topics.
- **`docs/project.md`**: This definitive source of truth file.
- **Core Modules** (`pdf_indexer/`):
  - `__main__.py`: Module entry point (`python -m pdf_indexer`).
  - `cli.py`: Typer commands mapping (`init`, `add-folder`, `scan`, `index`, `list`, `search`).
  - `config.py`: Module for loading `config.json` and `.env` securely.
  - `db.py`: SQLite operations.
  - `processor.py`: Text extraction using `pypdf`, `pdf2image`, `pytesseract`.
  - `scanner.py`: Folder traversal logic.
  - `llm.py`: Interaction with OpenRouter via `httpx`.
  - `html_builder.py`: HTML index file generation (legacy/alternative).
  - `indexer.py`: Handles fetching PDFs, generating structured JSON from LLM, and rendering a standalone, searchable HTML index.
  - `utils.py`: Shared logging and helper utilities.

## Database Schema (SQLite)

Database File: `knowledge.db`

**Table: `pdfs`**
- `id` (INTEGER PRIMARY KEY)
- `filename` (TEXT)
- `folder_path` (TEXT)
- `full_path` (TEXT UNIQUE)
- `mtime` (REAL)
- `page_count` (INTEGER)
- `text_length` (INTEGER)
- `used_ocr` (BOOLEAN)
- `extracted_text` (TEXT)
- `processed_at` (TIMESTAMP)

*Note: The schema includes full-text search support via an FTS5 virtual table named `pdfs_fts`.*

## Environment Configuration

The `.env` file must contain the following keys:
- `OPENROUTER_API_KEY`: API Key for accessing the OpenRouter LLM endpoint.
- `LLM_MODEL`: (Optional) The model name to use on OpenRouter, defaults to e.g., `openai/gpt-4o-mini`.

## Configuration Management

- `config.json`: Contains JSON configuration with the following fields:
  ```json
  {
      "folders": [
          "/data/data/com.termux/files/home/storage/downloads/Machine_Learning_Notes"
      ],
      "default_model": "qwen/qwen3.6-plus-preview:free",
      "ocr_lang": "eng",
      "min_text_length_for_ocr": 400
  }
  ```
- Application configuration is parsed, defaults are applied, and relative paths are resolved to absolute paths via the `pdf_indexer/config.py` module.

## Code Workflow

1. **Start**: User runs `python -m pdf_indexer scan` or `index` (or specifies a folder).
2. **Setup**: `.env` is loaded, `config.json` is verified. SQLite tables created via `init`.
3. **Scan**: `scanner.py` enumerates the PDF files in the target directories.
4. **Extraction**:
    - For each file, `processor.py` attempts standard pypdf text extraction per page.
    - If length < 400 chars, `pytesseract` OCR is invoked via `pdf2image`.
    - Data is written to SQLite (`db.py`).
5. **Summarization**: `llm.py` (or `indexer.py`) groups content by folder and requests topic hierarchies.
6. **Generation**: `indexer.py` generates a structured JSON payload from the OpenRouter LLM, dynamically constructing a modern, searchable, Dark-Mode compatible standalone HTML file directly in the target directory (e.g. `<target_folder>/FolderName.html`), overtaking the legacy `html_builder.py` logic.
