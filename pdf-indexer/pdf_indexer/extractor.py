from pypdf import PdfReader
import pytesseract
from pdf2image import convert_from_path
from PIL import ImageOps
from pdf_indexer.utils import logger

def process_pdf(pdf_path: str, ocr_threshold: int = 400) -> tuple[list[dict], bool]:
    pages_data = []
    used_ocr = False
    
    try:
        reader = PdfReader(pdf_path)
    except Exception as e:
        logger.error(f"Failed to open {pdf_path}: {e}")
        return [], False

    for page_num, page in enumerate(reader.pages):
        text = page.extract_text()
        text = text.strip() if text else ""
        
        if len(text) < ocr_threshold:
            logger.debug(f"Page {page_num+1} under threshold ({len(text)} chars). Using OCR.")
            used_ocr = True
            text = _ocr_page(pdf_path, page_num + 1)
            
        pages_data.append({
            "page_number": page_num + 1,
            "content": text
        })
        
    return pages_data, used_ocr

def _ocr_page(pdf_path: str, page_number: int) -> str:
    try:
        images = convert_from_path(pdf_path, first_page=page_number, last_page=page_number, fmt="jpeg")
        if not images:
            return ""
        img = images[0]
        
        # Preprocessing: Grayscale and basic thresholding logic compatible with light Termux environments
        img_gray = ImageOps.grayscale(img)
        text = pytesseract.image_to_string(img_gray)
        return text.strip()
    except Exception as e:
        logger.warning(f"OCR failed for {pdf_path} pg {page_number}: {e}")
        return ""
