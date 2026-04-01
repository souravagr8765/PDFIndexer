import sys
from pdf_indexer.cli import app
from pdf_indexer.utils import logger

if __name__ == "__main__":
    try:
        app()
    except Exception as e:
        logger.exception("An unexpected error occurred!")
        sys.exit(1)
