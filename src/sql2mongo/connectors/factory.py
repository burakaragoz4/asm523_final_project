# Kaynak tipine gore dogru konnektoru olusturur

from ..config import SOURCE_MSSQL, SOURCE_MYSQL
from .mssql_connector import MSSQLConnector
from .mysql_connector import MySQLConnector


def create_connector(config):
    if config.source_type == SOURCE_MYSQL:
        return MySQLConnector(config)
    if config.source_type == SOURCE_MSSQL:
        return MSSQLConnector(config)
    raise ValueError(f"Desteklenmeyen kaynak tipi: {config.source_type}")
