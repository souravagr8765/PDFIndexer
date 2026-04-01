import os
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config.json"

class AppConfig:
    def __init__(self):
        self.watched_folders = []
        self.default_model = "qwen/qwen3.6-plus-preview:free"
        self.ocr_lang = "eng"
        self.min_text_length_for_ocr = 400
        
        self.load_config()

    def load_config(self):
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                try:
                    data = json.load(f)
                    folders = data.get("folders", [])
                    # Ensure absolute paths
                    self.watched_folders = [str(Path(p).resolve()) for p in folders]
                    self.default_model = data.get("default_model", self.default_model)
                    self.ocr_lang = data.get("ocr_lang", self.ocr_lang)
                    self.min_text_length_for_ocr = data.get("min_text_length_for_ocr", self.min_text_length_for_ocr)
                    # Support legacy key from config.json if still present
                    if "ocr_threshold_chars" in data and "min_text_length_for_ocr" not in data:
                        self.min_text_length_for_ocr = data["ocr_threshold_chars"]
                except json.JSONDecodeError:
                    pass

config = AppConfig()
