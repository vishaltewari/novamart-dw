import logging
import time
from abc import ABC, abstractmethod
from typing import Any


class BaseETL(ABC):
    """Abstract base class defining the ETL template workflow."""

    def __init__(self, db_manager, logger: logging.Logger):
        self.db_manager = db_manager
        self.logger = logger
        self.rows_extracted = 0
        self.rows_cleaned = 0
        self.rows_loaded = 0
        self.errors_count = 0

    @abstractmethod
    def extract(self) -> Any:
        """Extract raw data from the source database."""

    @abstractmethod
    def transform(self, data: Any) -> Any:
        """Cleanse, standardize, and reshape extracted data."""

    @abstractmethod
    def load(self, data: Any) -> None:
        """Load transformed data into the target warehouse."""

    def run(self) -> None:
        """Execute the full ETL lifecycle with timing and metrics logging."""
        name = self.__class__.__name__
        start_time = time.perf_counter()
        self.logger.info(f"[{name}] Starting ETL job...")

        try:
            raw_data = self.extract()
            transformed_data = self.transform(raw_data)
            self.load(transformed_data)
        except Exception as exc:
            self.errors_count += 1
            self.logger.error(f"[{name}] ETL job failed: {exc}", exc_info=True)
            raise
        finally:
            elapsed = time.perf_counter() - start_time
            self.logger.info(
                f"[{name}] Summary | Extracted: {self.rows_extracted} | "
                f"Cleaned/Adjusted: {self.rows_cleaned} | Loaded: {self.rows_loaded} | "
                f"Errors: {self.errors_count} | Runtime: {elapsed:.2f}s"
            )