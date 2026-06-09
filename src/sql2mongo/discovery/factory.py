# Kaynak tipine gore dogru kesif sinifini olusturur

from ..config import SOURCE_MSSQL, SOURCE_MYSQL
from .mssql_discovery import MSSQLDiscovery
from .mysql_discovery import MySQLDiscovery


def create_discovery(connector):
    src = connector.config.source_type
    if src == SOURCE_MYSQL:
        return MySQLDiscovery(connector)
    if src == SOURCE_MSSQL:
        return MSSQLDiscovery(connector)
    raise ValueError(f"Desteklenmeyen kaynak tipi: {src}")
