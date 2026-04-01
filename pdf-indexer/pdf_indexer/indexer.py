import json
import httpx
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

from pdf_indexer.utils import logger

SYSTEM_PROMPT = """You are an expert technical librarian and document indexer. Your task is to analyze the provided compact text representations from a collection of PDF documents and generate a comprehensive, book-style hierarchical index.

You MUST structure the entire index as a single, valid JSON object following this exact schema:
{
  "index": [
    {
      "topic": "Main Topic Name (e.g., 'Artificial Intelligence')",
      "subtopics": [
        {
          "subtopic_name": "Subtopic Name (e.g., 'Neural Networks')",
          "links": [
            {
              "pdf_filename": "Filename.pdf",
              "starting_page": 5,
              "description": "Brief 1-sentence description",
              "relevance": "High"
            }
          ]
        }
      ]
    }
  ]
}

CRITICAL RULES:
1. ONLY return the valid JSON object. No markdown formatting around the JSON, no explanations, no text before or after.
2. The index should act as a book's table of contents, grouping related concepts found across multiple PDFs under logical, unified main topics and subtopics.
"""

USER_PROMPT_TEMPLATE = """Folder Name: {folder_name}
Documents Data (Compact Representation):
{compact_text}

Generate the JSON hierarchical index for the documents above. Ensure the JSON is valid and strictly follows the requested schema.
"""

def generate_html_index(folder_path: str, db_conn, openrouter_config: dict):
    logger.info(f"Generating HTML index for folder: {folder_path}")
    cursor = db_conn.cursor()
    cursor.execute("SELECT filename, page_count, extracted_text, full_path FROM pdfs WHERE folder_path = ?", (folder_path,))
    rows = cursor.fetchall()
    
    if not rows:
        logger.warning(f"No PDFs found in database for folder: {folder_path}")
        return
        
    compact_texts = []
    pdf_paths = {}
    
    # Process each row (using dict-like access if Row factory was set, else tuples)
    # The project.md says "The schema includes full-text search support". db.py get_pdfs_in_folder sets sqlite3.Row.
    # To be safe, let's detect dict or tuple.
    for row in rows:
        if isinstance(row, tuple):
            filename = row[0]
            page_count = row[1]
            extracted_text = row[2] or ""
            full_path = row[3]
        else:
            filename = row['filename']
            page_count = row['page_count']
            extracted_text = row['extracted_text'] or ""
            full_path = row['full_path']
            
        pdf_paths[filename] = full_path
        
        compact = extracted_text[:3000] if len(extracted_text) > 3000 else extracted_text
        compact_texts.append(f"--- File: {filename} ({page_count} pages) ---\nExcerpt: {compact}\n")
        
    compact_text_str = "\n".join(compact_texts)
    
    logger.info("Calling OpenRouter LLM to generate hierarchical index...")
    api_key = openrouter_config.get("api_key")
    model = openrouter_config.get("model", "qwen/qwen3.6-plus-preview:free")
    
    if not api_key:
        logger.error("OpenRouter API key is missing. Cannot generate index.")
        return
        
    folder_name = Path(folder_path).name
    user_prompt = USER_PROMPT_TEMPLATE.format(folder_name=folder_name, compact_text=compact_text_str)
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        "response_format": {"type": "json_object"}
    }
    
    try:
        response = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=120.0
        )
        response.raise_for_status()
        result = response.json()
        content = result['choices'][0]['message']['content'].strip()
        
        if content.startswith("```json"):
            content = content[7:]
        if content.endswith("```"):
            content = content[:-3]
        
        index_data = json.loads(content)
        
    except httpx.HTTPStatusError as e:
        logger.error(f"HTTP error from LLM API: {e.response.status_code} - {e.response.text}")
        return
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON response from LLM: {str(e)}")
        logger.debug(f"Raw LLM output: {content}")
        return
    except Exception as e:
        logger.error(f"Failed to generate index from LLM: {str(e)}")
        return

    out_path = Path(folder_path) / f"{folder_name}.html"
    _write_html_file(out_path, folder_name, index_data, pdf_paths)
    logger.info(f"✅ Successfully created standalone HTML index at {out_path}")

def _write_html_file(out_path: Path, folder_name: str, index_data: dict, pdf_paths: dict):
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    topics = index_data.get("index", [])
    
    html = f"""<!DOCTYPE html>
<html lang="en" class="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Index: {folder_name}</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script>
        tailwind.config = {{
            darkMode: 'class',
            theme: {{
                extend: {{
                    colors: {{
                        gray: {{
                            900: '#111827',
                            800: '#1f2937',
                            700: '#374151',
                        }}
                    }}
                }}
            }}
        }}
    </script>
    <style>
        /* CSS to hide details marker and add arrow animation */
        details > summary {{ list-style: none; }}
        details > summary::-webkit-details-marker {{ display: none; }}
        details[open] > summary .arrow {{ transform: rotate(90deg); }}
    </style>
</head>
<body class="bg-gray-50 dark:bg-gray-900 text-gray-900 dark:text-gray-100 min-h-screen font-sans transition-colors duration-200">
    <header class="sticky top-0 z-50 bg-white dark:bg-gray-800 shadow-md">
        <div class="max-w-5xl mx-auto px-4 py-4 flex flex-col sm:flex-row justify-between items-center gap-4">
            <h1 class="text-2xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-500 to-indigo-500">
                📚 {folder_name} Index
            </h1>
            
            <div class="flex items-center gap-4 w-full sm:w-auto">
                <div class="relative w-full sm:w-64">
                    <input type="text" id="searchInput" placeholder="Search topics..." 
                           class="w-full px-4 py-2 rounded-lg bg-gray-100 dark:bg-gray-700 border-none focus:ring-2 focus:ring-blue-500 text-sm placeholder-gray-400">
                </div>
                <button onclick="toggleTheme()" class="p-2 rounded-lg bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600 transition-colors" title="Toggle Dark/Light Mode">
                    🌓
                </button>
            </div>
        </div>
    </header>

    <main class="max-w-5xl mx-auto px-4 py-8">
        <div class="flex justify-between items-center mb-6">
            <div class="text-sm text-gray-500 dark:text-gray-400 font-mono">
                Last indexed: {now_str}
            </div>
            <button onclick="regenerateIndex()" 
                    class="px-4 py-2 text-sm bg-blue-600 hover:bg-blue-700 text-white rounded-lg shadow-sm font-medium transition-colors flex items-center gap-2">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"></path></svg>
                Regenerate
            </button>
        </div>

        <div id="indexContainer" class="space-y-6">
"""
    
    for t_idx, topic in enumerate(topics):
        topic_name = topic.get("topic", "Unnamed Topic")
        html += f"""
            <details class="topic-item group bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 overflow-hidden" open>
                <summary class="cursor-pointer px-6 py-4 bg-gray-50 dark:bg-gray-800/50 hover:bg-gray-100 dark:hover:bg-gray-700/50 flex items-center justify-between transition-colors focus:outline-none focus:bg-gray-100 dark:focus:bg-gray-700/50">
                    <h2 class="text-lg font-semibold topic-title text-gray-800 dark:text-gray-100">{topic_name}</h2>
                    <span class="arrow transition-transform duration-200 text-gray-400">▶</span>
                </summary>
                
                <div class="p-6 space-y-6">
"""
        subtopics = topic.get("subtopics", [])
        for sub in subtopics:
            sub_name = sub.get("subtopic_name", "Unnamed Subtopic")
            html += f"""
                    <div class="subtopic-item border-l-2 border-blue-500 pl-4">
                        <h3 class="text-base font-medium mb-3 text-gray-700 dark:text-gray-300 subtopic-title">{sub_name}</h3>
                        <div class="grid gap-3">
"""
            links = sub.get("links", [])
            for link in links:
                pdf_filename = link.get("pdf_filename", "Unknown.pdf")
                start_page = link.get("starting_page", 1)
                desc = link.get("description", "")
                relevance = link.get("relevance", "Medium")
                
                # Safe URI generation for files
                fpath = pdf_paths.get(pdf_filename, pdf_filename)
                try:
                    file_uri = Path(fpath).resolve().as_uri()
                except Exception:
                    file_uri = f"file:///{fpath}"
                    
                href = f"{file_uri}#page={start_page}"
                
                color_class = "text-green-600 dark:text-green-400 bg-green-50 dark:bg-green-900/30" if relevance.lower() == "high" else ("text-yellow-600 dark:text-yellow-400 bg-yellow-50 dark:bg-yellow-900/30" if relevance.lower() == "medium" else "text-gray-500 dark:text-gray-400 bg-gray-50 dark:bg-gray-800")
                
                html += f"""
                            <a href="{href}" target="_blank" 
                               class="flex flex-col sm:flex-row sm:items-start justify-between p-3 rounded-lg bg-gray-50 dark:bg-gray-700/30 hover:bg-blue-50 dark:hover:bg-blue-900/20 border border-gray-100 dark:border-gray-700 transition-all group/link gap-2">
                                <div class="flex-1">
                                    <span class="font-medium text-blue-600 dark:text-blue-400 group-hover/link:underline text-sm sm:text-base">
                                        👉 {pdf_filename} (p.{start_page})
                                    </span>
                                    <p class="text-sm text-gray-600 dark:text-gray-400 mt-1">{desc}</p>
                                </div>
                                <span class="text-xs px-2.5 py-1 rounded-full {color_class} font-medium tracking-wide self-start uppercase">
                                    {relevance}
                                </span>
                            </a>
"""
            html += """
                        </div>
                    </div>
"""
        html += """
                </div>
            </details>
"""

    html += """
        </div>
        
        <div class="mt-12 pt-8 border-t border-gray-200 dark:border-gray-800 mb-12">
            <h3 class="text-xl font-semibold mb-4 text-gray-800 dark:text-gray-200">Indexed Documents</h3>
            <ul class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
"""
    for fname, fpath in pdf_paths.items():
        try:
            file_uri = Path(fpath).resolve().as_uri()
        except:
            file_uri = f"file:///{fpath}"
        html += f"""
                <li>
                    <a href="{file_uri}" target="_blank" class="flex items-center p-3 rounded-lg bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 hover:shadow-md hover:border-blue-300 dark:hover:border-blue-700 transition-all group">
                        <span class="text-red-500 mr-3 text-xl group-hover:scale-110 transition-transform">📕</span>
                        <span class="text-sm font-medium text-gray-700 dark:text-gray-300 truncate" title="{fname}">{fname}</span>
                    </a>
                </li>
"""

    html += f"""
            </ul>
        </div>
    </main>

    <script>
        // Real-time Search functionality
        const searchInput = document.getElementById('searchInput');
        searchInput.addEventListener('input', (e) => {{
            const term = e.target.value.toLowerCase();
            const topics = document.querySelectorAll('.topic-item');
            
            topics.forEach(topic => {{
                let topicVisible = false;
                const topicTitle = topic.querySelector('.topic-title').textContent.toLowerCase();
                
                if (topicTitle.includes(term)) {{
                    topicVisible = true;
                    // Show all subtopics if main topic matches
                    topic.querySelectorAll('.subtopic-item').forEach(sub => sub.style.display = 'block');
                }} else {{
                    const subtopics = topic.querySelectorAll('.subtopic-item');
                    subtopics.forEach(sub => {{
                        const subTitle = sub.querySelector('.subtopic-title').textContent.toLowerCase();
                        const descText = sub.textContent.toLowerCase(); // includes all link texts and descriptions
                        if (subTitle.includes(term) || descText.includes(term)) {{
                            sub.style.display = 'block';
                            topicVisible = true;
                        }} else {{
                            sub.style.display = 'none';
                        }}
                    }});
                }}
                
                topic.style.display = topicVisible ? 'block' : 'none';
                
                // Auto-expand if there's a search match
                if (term.length > 0 && topicVisible) {{
                    topic.setAttribute('open', '');
                }} else if (term.length === 0) {{
                    // Reset to open default when search is cleared
                    topic.setAttribute('open', '');
                }}
            }});
        }});

        // Theme toggle with local storage persistence
        function toggleTheme() {{
            const html = document.documentElement;
            html.classList.toggle('dark');
            const isDark = html.classList.contains('dark');
            localStorage.setItem('theme', isDark ? 'dark' : 'light');
        }}

        // Initialize theme based on preferences
        (function() {{
            const savedTheme = localStorage.getItem('theme');
            const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
            
            if (savedTheme === 'light' || (!savedTheme && !prefersDark)) {{
                document.documentElement.classList.remove('dark');
            }}
        }})();

        // Regenerate command function
        function regenerateIndex() {{
            const cmd = `python main.py process --all`; // Depending on specific CLI alias
            alert(`To regenerate this index, please run the corresponding CLI command.\\n\\nExample:\\n${{cmd}}`);
            console.log("Command:", cmd);
        }}
    </script>
</body>
</html>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
