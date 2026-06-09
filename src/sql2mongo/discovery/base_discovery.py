# Sema kesfi icin taban sinif.
# MySQL ve MSSQL kendi sistem tablolarini sorgulayip ortak DatabaseSchema modelini doldurur.

import abc
from datetime import datetime

from .schema_model import DatabaseSchema


class SchemaDiscovery(abc.ABC):

    def __init__(self, connector):
        self.connector = connector
        self.db_name = connector.config.database

    def discover(self):
        print(f"[BILGI] Sema kesfi basliyor (veritabani: {self.db_name})")
        schema = DatabaseSchema(
            database_name=self.db_name,
            source_type=self.connector.config.source_type,
            discovered_at=datetime.now().isoformat(timespec="seconds"),
        )

        schema.tables = self.discover_tables()
        print(f"[BILGI]   {len(schema.tables)} tablo bulundu.")

        for table in schema.tables:
            try:
                self.discover_columns(table)
                self.discover_primary_key(table)
                self.discover_foreign_keys(table)
                self.discover_indexes(table)
                self.discover_constraints(table)
                self.discover_row_count(table)
            except Exception as exc:
                # Bir tablonun hatasi digerlerini durdurmasin
                print(f"[HATA] Tablo '{table.name}' kesfedilirken hata: {exc}")

        try:
            triggers = self.discover_triggers()
            schema.triggers = triggers
            for trg in triggers:
                tbl = schema.table(trg.table)
                if tbl:
                    tbl.triggers.append(trg)
            print(f"[BILGI]   {len(triggers)} trigger bulundu.")
        except Exception as exc:
            print(f"[HATA] Trigger kesfi sirasinda hata: {exc}")

        try:
            schema.routines = self.discover_routines()
            print(f"[BILGI]   {len(schema.routines)} routine bulundu.")
        except Exception as exc:
            print(f"[HATA] Routine kesfi sirasinda hata: {exc}")

        print(f"[BILGI] Sema kesfi tamamlandi. Ozet: {schema.summary()}")
        return schema

    @abc.abstractmethod
    def discover_tables(self): pass

    @abc.abstractmethod
    def discover_columns(self, table): pass

    @abc.abstractmethod
    def discover_primary_key(self, table): pass

    @abc.abstractmethod
    def discover_foreign_keys(self, table): pass

    @abc.abstractmethod
    def discover_indexes(self, table): pass

    @abc.abstractmethod
    def discover_constraints(self, table): pass

    @abc.abstractmethod
    def discover_triggers(self): pass

    @abc.abstractmethod
    def discover_routines(self): pass

    def discover_row_count(self, table):
        q = self.connector.quote_identifier
        prefix = f"{q(table.schema)}." if table.schema else ""
        sql = f"SELECT COUNT(*) AS cnt FROM {prefix}{q(table.name)}"
        rows = self.connector.fetch_all(sql)
        table.row_count = int(rows[0]["cnt"]) if rows else 0
