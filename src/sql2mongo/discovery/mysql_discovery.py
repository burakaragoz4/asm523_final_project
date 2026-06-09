from .base_discovery import SchemaDiscovery
from .schema_model import (
    Column,
    Constraint,
    ForeignKey,
    Index,
    Routine,
    Table,
    Trigger,
)


class MySQLDiscovery(SchemaDiscovery):
    """MySQL information_schema uzerinden sema kesfi yapar."""

    def discover_tables(self):
        sql = """
            SELECT TABLE_NAME, TABLE_COMMENT
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'
            ORDER BY TABLE_NAME
        """
        rows = self.connector.fetch_all(sql, (self.db_name,))
        return [
            Table(name=r["TABLE_NAME"], schema=None, comment=r.get("TABLE_COMMENT") or None)
            for r in rows
        ]

    def discover_columns(self, table):
        sql = """
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_DEFAULT,
                   COLUMN_KEY, EXTRA, CHARACTER_MAXIMUM_LENGTH,
                   NUMERIC_PRECISION, NUMERIC_SCALE, ORDINAL_POSITION, COLUMN_COMMENT
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
            ORDER BY ORDINAL_POSITION
        """
        rows = self.connector.fetch_all(sql, (self.db_name, table.name))
        for r in rows:
            table.columns.append(
                Column(
                    name=r["COLUMN_NAME"],
                    data_type=r["DATA_TYPE"],
                    is_nullable=(r["IS_NULLABLE"] == "YES"),
                    default=r["COLUMN_DEFAULT"],
                    is_primary_key=(r["COLUMN_KEY"] == "PRI"),
                    is_auto_increment=("auto_increment" in (r.get("EXTRA") or "").lower()),
                    char_max_length=r["CHARACTER_MAXIMUM_LENGTH"],
                    numeric_precision=r["NUMERIC_PRECISION"],
                    numeric_scale=r["NUMERIC_SCALE"],
                    ordinal_position=r["ORDINAL_POSITION"],
                    comment=r.get("COLUMN_COMMENT") or None,
                )
            )

    def discover_primary_key(self, table):
        sql = """
            SELECT k.COLUMN_NAME
            FROM information_schema.TABLE_CONSTRAINTS t
            JOIN information_schema.KEY_COLUMN_USAGE k
              ON t.CONSTRAINT_NAME = k.CONSTRAINT_NAME
             AND t.TABLE_SCHEMA = k.TABLE_SCHEMA
             AND t.TABLE_NAME = k.TABLE_NAME
            WHERE t.CONSTRAINT_TYPE = 'PRIMARY KEY'
              AND t.TABLE_SCHEMA = %s AND t.TABLE_NAME = %s
            ORDER BY k.ORDINAL_POSITION
        """
        rows = self.connector.fetch_all(sql, (self.db_name, table.name))
        table.primary_key = [r["COLUMN_NAME"] for r in rows]

    def discover_foreign_keys(self, table):
        sql = """
            SELECT k.CONSTRAINT_NAME, k.COLUMN_NAME, k.REFERENCED_TABLE_NAME,
                   k.REFERENCED_COLUMN_NAME, r.UPDATE_RULE, r.DELETE_RULE,
                   k.ORDINAL_POSITION
            FROM information_schema.KEY_COLUMN_USAGE k
            JOIN information_schema.REFERENTIAL_CONSTRAINTS r
              ON k.CONSTRAINT_NAME = r.CONSTRAINT_NAME
             AND k.CONSTRAINT_SCHEMA = r.CONSTRAINT_SCHEMA
            WHERE k.TABLE_SCHEMA = %s AND k.TABLE_NAME = %s
              AND k.REFERENCED_TABLE_NAME IS NOT NULL
            ORDER BY k.CONSTRAINT_NAME, k.ORDINAL_POSITION
        """
        rows = self.connector.fetch_all(sql, (self.db_name, table.name))
        grouped = {}
        for r in rows:
            name = r["CONSTRAINT_NAME"]
            if name not in grouped:
                grouped[name] = ForeignKey(
                    name=name,
                    columns=[],
                    ref_table=r["REFERENCED_TABLE_NAME"],
                    ref_columns=[],
                    on_update=r.get("UPDATE_RULE"),
                    on_delete=r.get("DELETE_RULE"),
                )
            grouped[name].columns.append(r["COLUMN_NAME"])
            grouped[name].ref_columns.append(r["REFERENCED_COLUMN_NAME"])
        table.foreign_keys = list(grouped.values())

    def discover_indexes(self, table):
        sql = """
            SELECT INDEX_NAME, COLUMN_NAME, NON_UNIQUE, INDEX_TYPE, SEQ_IN_INDEX
            FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
            ORDER BY INDEX_NAME, SEQ_IN_INDEX
        """
        rows = self.connector.fetch_all(sql, (self.db_name, table.name))
        grouped = {}
        for r in rows:
            name = r["INDEX_NAME"]
            if name not in grouped:
                grouped[name] = Index(
                    name=name,
                    columns=[],
                    is_unique=(int(r["NON_UNIQUE"]) == 0),
                    is_primary=(name == "PRIMARY"),
                    index_type=r.get("INDEX_TYPE"),
                )
            grouped[name].columns.append(r["COLUMN_NAME"])
        table.indexes = list(grouped.values())

    def discover_constraints(self, table):
        constraints = []

        sql = """
            SELECT CONSTRAINT_NAME, CONSTRAINT_TYPE
            FROM information_schema.TABLE_CONSTRAINTS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
        """
        rows = self.connector.fetch_all(sql, (self.db_name, table.name))
        for r in rows:
            constraints.append(
                Constraint(name=r["CONSTRAINT_NAME"], constraint_type=r["CONSTRAINT_TYPE"])
            )

        # CHECK_CONSTRAINTS tablosu yalnizca MySQL 8.0.16+ surumlerinde vardir
        check_sql = """
            SELECT cc.CONSTRAINT_NAME, cc.CHECK_CLAUSE
            FROM information_schema.CHECK_CONSTRAINTS cc
            JOIN information_schema.TABLE_CONSTRAINTS tc
              ON cc.CONSTRAINT_NAME = tc.CONSTRAINT_NAME
             AND cc.CONSTRAINT_SCHEMA = tc.CONSTRAINT_SCHEMA
            WHERE tc.TABLE_SCHEMA = %s AND tc.TABLE_NAME = %s
        """
        try:
            check_rows = self.connector.fetch_all(check_sql, (self.db_name, table.name))
        except Exception as e:
            check_rows = []
            print(f"[UYARI] CHECK_CONSTRAINTS sorgulanamadi (eski MySQL surumu olabilir): {e}")

        for r in check_rows:
            constraints.append(
                Constraint(
                    name=r["CONSTRAINT_NAME"],
                    constraint_type="CHECK",
                    definition=r.get("CHECK_CLAUSE"),
                )
            )

        table.constraints = constraints

    def discover_triggers(self):
        sql = """
            SELECT TRIGGER_NAME, EVENT_OBJECT_TABLE, ACTION_TIMING,
                   EVENT_MANIPULATION, ACTION_STATEMENT
            FROM information_schema.TRIGGERS
            WHERE TRIGGER_SCHEMA = %s
            ORDER BY TRIGGER_NAME
        """
        rows = self.connector.fetch_all(sql, (self.db_name,))
        return [
            Trigger(
                name=r["TRIGGER_NAME"],
                table=r["EVENT_OBJECT_TABLE"],
                timing=r["ACTION_TIMING"],
                event=r["EVENT_MANIPULATION"],
                statement=r.get("ACTION_STATEMENT"),
            )
            for r in rows
        ]

    def discover_routines(self):
        sql = """
            SELECT ROUTINE_NAME, ROUTINE_TYPE, DTD_IDENTIFIER, ROUTINE_DEFINITION
            FROM information_schema.ROUTINES
            WHERE ROUTINE_SCHEMA = %s
            ORDER BY ROUTINE_TYPE, ROUTINE_NAME
        """
        rows = self.connector.fetch_all(sql, (self.db_name,))
        routines = []
        for r in rows:
            routines.append(
                Routine(
                    name=r["ROUTINE_NAME"],
                    routine_type=r["ROUTINE_TYPE"],
                    definition=r.get("ROUTINE_DEFINITION"),
                    return_type=r.get("DTD_IDENTIFIER") if r["ROUTINE_TYPE"] == "FUNCTION" else None,
                )
            )
        return routines
