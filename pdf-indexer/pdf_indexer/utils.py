import logging
from rich.logging import RichHandler

def setup_logger(name="pdf-indexer"):
    logging.basicConfig(
        level="INFO",
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True, markup=True)]
    )
    return logging.getLogger(name)

logger = setup_logger()
