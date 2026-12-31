import os
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv

load_dotenv()


class DatabaseConnectionError(Exception):
    """Raised when a database connection or query fails."""


class TransformationError(Exception):
    """Raised when data transformation or cleansing encounters an unrecoverable error."""


class DatabaseManager:
    """Encapsulates database credentials, connection pooling, and transaction management."""

    def __init__(self):
        self._host = os.getenv("DB_HOST", "localhost")
        self._port = int(os.getenv("DB_PORT", 3306))
        self._user = os.getenv("DB_USER")
        self._password = os.getenv("DB_PASSWORD")
        self._oltp_db = os.getenv("OLTP_DB", "novamart_oltp")
        self._dw_db = os.getenv("DW_DB", "novamart_dw")

        if not self._user or self._password is None:
            raise DatabaseConnectionError("Missing DB_USER or DB_PASSWORD in .env file.")

    def _connect(self, database: str):
        try:
            return mysql.connector.connect(
                host=self._host,
                port=self._port,
                user=self._user,
                password=self._password,
                database=database,
            )
        except Error as exc:
            raise DatabaseConnectionError(f"Failed to connect to database '{database}': {exc}") from exc

    def get_oltp_connection(self):
        return self._connect(self._oltp_db)

    def get_dw_connection(self):
        return self._connect(self._dw_db)