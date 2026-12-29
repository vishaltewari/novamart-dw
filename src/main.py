import logging
import os
import sys

# Ensure project root is on sys.path so `python src/main.py` works cleanly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.db_manager import DatabaseManager
from src.dimension_etl import DateETL, StoreETL, ProductETL, CustomerETL
from src.fact_etl import SalesETL


def setup_logger(log_file: str = "etl_pipeline.log") -> logging.Logger:
    logger = logging.getLogger("NovaMartETL")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")

        fh = logging.FileHandler(log_file, mode="w", encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)

        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        logger.addHandler(sh)
    return logger


def main():
    logger = setup_logger()
    logger.info("=== NovaMart ETL Pipeline Started ===")

    db_manager = DatabaseManager()

    # Load dimensions first, Fact_Sales last
    pipeline_steps = [
        DateETL(db_manager, logger, start_date="2025-01-01", end_date="2027-12-31"),
        StoreETL(db_manager, logger),
        ProductETL(db_manager, logger),
        CustomerETL(db_manager, logger),
        SalesETL(db_manager, logger),
    ]

    for step in pipeline_steps:
        step.run()

    logger.info("=== NovaMart ETL Pipeline Completed Successfully ===")


if __name__ == "__main__":
    main()