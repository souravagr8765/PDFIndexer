# 📚 PDF Indexer

A powerful, modular CLI tool that scans PDFs, extracts text (with OCR fallback), stores metadata locally, and generates smart, hierarchical, and searchable HTML indexes using LLMs. Fully compatible with Android via Termux!

---

## 🚀 Installation on Termux (Android)

To get started on your Android device using Termux, run the following commands to install the necessary system and Python dependencies:

### 1. System Dependencies
Install Python, Tesseract OCR (for scanned documents), and Poppler (for PDF to image conversion):
```bash
pkg install python tesseract-ocr poppler
```

> **Note for Custom Termux Environments:** If you are using a Glibc-based environment (like termux-pacman) and previously encountered `libsqlite3.so.0` errors, you no longer need pacman. The script automatically falls back to the `pysqlite3-binary` module as a standalone library.

### 2. Python Packages
Install the required libraries (or just `pip install -r requirements.txt`):
```bash
pip install pymupdf pdf2image pillow pytesseract typer rich python-dotenv httpx pysqlite3-binary
```

---

## ⚙️ Configuration

### Getting a Free OpenRouter API Key
This project utilizes Large Language Models (LLMs) to intelligently structure the index. You can access free models via OpenRouter:
1. Visit [OpenRouter.ai](https://openrouter.ai/) and create an account.
2. Navigate to the **Keys** section in your dashboard.
3. Click **Create Key** to generate your API key.
4. You can use free models (e.g., `google/gemini-2.5-flash:free` or `meta-llama/llama-3-8b-instruct:free`).

### Example `config.json`
Create a `config.json` file to configure your directories and API settings:

```json
{
  "watch_folders": [
    "/storage/emulated/0/Download/Books"
  ],
  "db_path": "pdf_metadata.db",
  "ocr_language": "eng",
  "llm_model": "google/gemini-2.5-flash:free",
  "openrouter_api_key": "YOUR_OPENROUTER_API_KEY",
  "output_dir": "indexes"
}
```

---

## 🛠️ How to Run

The PDF Indexer operates through a beautifully formatted CLI using `Typer` and `Rich`. A typical workflow involves scanning your folders to extract text, followed by generating the HTML index.

To run both sequentially, use:

```bash
python -m pdf_indexer scan && python -m pdf_indexer index "MyFolder"
```

- **`scan`**: Traverses the configured `watch_folders`, extracts text using PyMuPDF (and Tesseract OCR if needed), and stores the metadata in the local SQLite database.
- **`index "MyFolder"`**: Analyzes the database, uses the LLM to structure the content interactively, and generates a modern, styled HTML index for the specified folder.

---

## ⚠️ Limitations & Android PDF Viewers

### PDF Page Jumping Support (`#page=N`)
The generated HTML index provides direct links to specific pages in your PDFs using the `#page=N` URL fragment (e.g., `document.pdf#page=15`). This allows you to jump directly to the relevant content.

- **Support:** Advanced PDF reader apps and most desktop web browsers correctly interpret this URL fragment and will instantly jump straight to the targeted page.
- **Limitation:** Be aware that **some default Android PDF viewers may ignore the `#page=` fragment**. When clicking a link using these viewers, the PDF will open, but it may start at Page 1 instead of the linked page. For the optimal experience on Android, try using a third-party PDF reader or a capable mobile browser to handle the file links.
