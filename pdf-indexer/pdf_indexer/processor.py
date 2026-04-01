import os
import sys
from pypdf import PdfReader
from pdf2image import convert_from_path
import pytesseract
from PIL import Image, ImageEnhance, ImageFilter

def is_termux():
    """Detect if the script is running inside Termux."""
    return "com.termux" in os.environ.get("PREFIX", "") or "com.termux" in sys.prefix

def get_termux_bin_path():
    """Returns the expected binary path in Termux."""
    prefix = os.environ.get("PREFIX", "/data/data/com.termux/files/usr")
    return os.path.join(prefix, "bin")

def preprocess_image_for_ocr(image: Image.Image) -> Image.Image:
    """
    Apply basic image preprocessing for better OCR accuracy.
    Converts to grayscale, enhances contrast, and applies slight sharpening.
    """
    # Convert to grayscale
    img = image.convert("L")
    # Enhance contrast
    enhancer = ImageEnhance.Contrast(img)
    img = enhancer.enhance(2.0)
    # Apply a slight sharpening filter
    img = img.filter(ImageFilter.SHARPEN)
    return img

def process_pdf(pdf_path: str) -> dict:
    """
    Extracts text from a PDF page-by-page.
    Tries pypdf first. If the total clean text is less than 400 characters,
    it falls back to doing OCR on each page using pdf2image and pytesseract.

    Returns:
        dict: {
            "full_text": str,
            "page_texts": dict,
            "page_count": int,
            "used_ocr": bool,
            "success": bool
        }
    """
    result = {
        "full_text": "",
        "page_texts": {},
        "page_count": 0,
        "used_ocr": False,
        "success": False
    }

    if not os.path.exists(pdf_path):
        return result

    try:
        # 1. Try extraction using pypdf
        reader = PdfReader(pdf_path)
        result["page_count"] = len(reader.pages)
        
        page_texts = {}
        total_text_length = 0
        
        for page_num, page in enumerate(reader.pages):
            text = page.extract_text()
            text = text.strip() if text else ""
            page_texts[page_num + 1] = text
            total_text_length += len(text)
        
        # If total clean text extracted is 400 chars or more, return success
        if total_text_length >= 400:
            result["page_texts"] = page_texts
            result["full_text"] = "\n\n".join(text for text in page_texts.values() if text)
            result["success"] = True
            return result
        
        # 2. Fallback to OCR if less than 400 characters found
        result["used_ocr"] = True
        
        # Handle Termux paths specifically
        poppler_path = None
        if is_termux():
            bin_path = get_termux_bin_path()
            poppler_path = bin_path
            # Set pytesseract path specifically for Termux
            tesseract_cmd = os.path.join(bin_path, "tesseract")
            if os.path.exists(tesseract_cmd):
                pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
            
        kwargs = {}
        if poppler_path and os.path.exists(poppler_path):
            kwargs["poppler_path"] = poppler_path
            
        # Convert PDF to images
        images = convert_from_path(pdf_path, dpi=300, **kwargs)
        
        ocr_page_texts = {}
        result["page_count"] = len(images)
        
        for i, img in enumerate(images):
            # Preprocess to improve tesseract accuracy
            processed_img = preprocess_image_for_ocr(img)
            # Extract text via Tesseract
            text = pytesseract.image_to_string(processed_img).strip()
            ocr_page_texts[i + 1] = text
            
        result["page_texts"] = ocr_page_texts
        result["full_text"] = "\n\n".join(text for text in ocr_page_texts.values() if text)
        result["success"] = True
        
    except Exception as e:
        print(f"Error processing PDF '{pdf_path}': {e}")
        result["success"] = False
        
    return result
