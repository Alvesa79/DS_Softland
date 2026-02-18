
import logging
import sys

def configurar_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler("DS_SOFTLAND.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout)
        ]
    )
