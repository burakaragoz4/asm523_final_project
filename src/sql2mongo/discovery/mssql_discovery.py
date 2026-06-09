# MSSQL sema kesfi - sys.* sistem tablolari uzerinden.
# Not: pyodbc parametre yer tutucusu olarak '?' kullanir (MySQL'deki %s degil).

from .base_discovery import SchemaDiscovery
from .schema_model import Column, Constraint, ForeignKey, Index, Routine, Table, Trigger


class MSSQLDiscovery(SchemaDiscovery):

    def discover_tables(self):
        sql = """
            SELECT s.name AS schema_name, t.name AS table_name
            FROM sys.tables t
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            ORDER BY s.name, t.name
        """
        rows = self.connector.fetch_all(sql)
        return [Table(name=r["table_name"], schema=r["schema_name"]) for r in rows]

    def discover_columns(self, table):
        sql = """
            SELECT c.name AS column_name,
                   ty.name AS data_type,
                   c.is_nullable,
                   c.is_identity,
                   c.max_length,
                   c.precision,
                   c.scale,
                   c.column_id,
                   dc.definition AS default_def
            FROM sys.columns c
            JOIN sys.types ty ON c.user_type_id = ty.user_type_id
            JOIN sys.tables t ON c.object_id = t.object_id
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            LEFT JOIN sys.default_constraints dc ON c.default_object_id = dc.object_id
            WHERE t.name = ? AND s.name = ?
            ORDER BY c.column_id
        """
        rows = self.connector.fetch_all(sql, (table.name, table.schema))
        for r in rows:
            table.columns.append(
                Column(
                    name=r["column_name"],
                    data_type=r["data_type"],
                    is_nullable=bool(r["is_nullable"]),
                    default=r.get("default_def"),
                    is_auto_increment=bool(r["is_identity"]),
                    char_max_length=(r["max_length"] if r["max_length"] not in (None, -1) else None),
                    numeric_precision=r["precision"],
                    numeric_scale=r["scale"],
                    ordinal_position=r["column_id"],
                )
            )

    def discover_primary_key(self, table):
        sql = """
            SELECT col.name AS column_name
            FROM sys.indexes i
            JOIN sys.index_columns ic ON i.object_id = ic.object_id AND i.index_id = ic.index_id
            JOIN sys.columns col ON ic.object_id = col.object_id AND ic.column_id = col.column_id
            JOIN sys.tables t ON i.object_id = t.object_id
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            WHERE i.is_primary_key = 1 AND t.name = ? AND s.name = ?
            ORDER BY ic.key_ordinal
        """
        rows = self.connector.fetch_all(sql, (table.name, table.schema))
        pk_cols = [r["column_name"] for r in rows]
        table.primary_key = pk_cols
        for c in table.columns:
            if c.name in pk_cols:
                c.is_primary_key = True

    def discover_foreign_keys(self, table):
        sql = """
            SELECT fk.name AS fk_name,
                   pc.name AS column_name,
                   rt.name AS ref_table,
                   rc.name AS ref_column,
                   fk.update_referential_action_desc AS on_update,
                   fk.delete_referential_action_desc AS on_delete,
                   fkc.constraint_column_id
            FROM sys.foreign_keys fk
            JOIN sys.foreign_key_columns fkc ON fk.object_id = fkc.constraint_object_id
            JOIN sys.tables pt ON fk.parent_object_id = pt.object_id
            JOIN sys.schemas ps ON pt.schema_id = ps.schema_id
            JOIN sys.columns pc ON fkc.parent_object_id = pc.object_id AND fkc.parent_column_id = pc.column_id
            JOIN sys.tables rt ON fk.referenced_object_id = rt.object_id
            JOIN sys.columns rc ON fkc.referenced_object_id = rc.object_id AND fkc.referenced_column_id = rc.column_id
            WHERE pt.name = ? AND ps.name = ?
            ORDER BY fk.name, fkc.constraint_column_id
        """
        rows = self.connector.fetch_all(sql, (table.name, table.schema))
        grouped = {}
        for r in rows:
            name = r["fk_name"]
            if name not in grouped:
                grouped[name] = ForeignKey(
                    name=name,
                    columns=[],
                    ref_table=r["ref_table"],
                    ref_columns=[],
                    on_update=r.get("on_update"),
                    on_delete=r.get("on_delete"),
                )
            grouped[name].columns.append(r["column_name"])
            grouped[name].ref_columns.append(r["ref_column"])
        table.foreign_keys = list(grouped.values())

    def discover_indexes(self, table):
        sql = """
            SELECT i.name AS index_name, col.name AS column_name,
                   i.is_unique, i.is_primary_key, i.type_desc, ic.key_ordinal
            FROM sys.indexes i
            JOIN sys.index_columns ic ON i.object_id = ic.object_id AND i.index_id = ic.index_id
            JOIN sys.columns col ON ic.object_id = col.object_id AND ic.column_id = col.column_id
            JOIN sys.tables t ON i.object_id = t.object_id
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            WHERE t.name = ? AND s.name = ? AND i.name IS NOT NULL
            ORDER BY i.name, ic.key_ordinal
        """
        rows = self.connector.fetch_all(sql, (table.name, table.schema))
        grouped = {}
        for r in rows:
            name = r["index_name"]
            if name not in grouped:
                grouped[name] = Index(
                    name=name,
                    columns=[],
                    is_unique=bool(r["is_unique"]),
                    is_primary=bool(r["is_primary_key"]),
                    index_type=r.get("type_desc"),
                )
            grouped[name].columns.append(r["column_name"])
        table.indexes = list(grouped.values())

    def discover_constraints(self, table):
        constraints = []

        # CHECK constraint'leri
        check_sql = """
            SELECT cc.name AS constraint_name, cc.definition
            FROM sys.check_constraints cc
            JOIN sys.tables t ON cc.parent_object_id = t.object_id
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            WHERE t.name = ? AND s.name = ?
        """
        for r in self.connector.fetch_all(check_sql, (table.name, table.schema)):
            constraints.append(
                Constraint(
                    name=r["constraint_name"],
                    constraint_type="CHECK",
                    definition=r.get("definition"),
                )
            )

        # UNIQUE constraint'leri
        uq_sql = """
            SELECT i.name AS constraint_name
            FROM sys.indexes i
            JOIN sys.tables t ON i.object_id = t.object_id
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            WHERE i.is_unique_constraint = 1 AND t.name = ? AND s.name = ?
        """
        for r in self.connector.fetch_all(uq_sql, (table.name, table.schema)):
            constraints.append(
                Constraint(name=r["constraint_name"], constraint_type="UNIQUE")
            )

        # DEFAULT constraint'leri
        df_sql = """
            SELECT dc.name AS constraint_name, dc.definition, col.name AS column_name
            FROM sys.default_constraints dc
            JOIN sys.tables t ON dc.parent_object_id = t.object_id
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            JOIN sys.columns col ON dc.parent_object_id = col.object_id AND dc.parent_column_id = col.column_id
            WHERE t.name = ? AND s.name = ?
        """
        for r in self.connector.fetch_all(df_sql, (table.name, table.schema)):
            constraints.append(
                Constraint(
                    name=r["constraint_name"],
                    constraint_type="DEFAULT",
                    definition=r.get("definition"),
                    columns=[r["column_name"]],
                )
            )

        table.constraints = constraints

    def discover_triggers(self):
        sql = """
            SELECT tr.name AS trigger_name,
                   t.name AS table_name,
                   OBJECT_DEFINITION(tr.object_id) AS definition,
                   tr.is_instead_of_trigger
            FROM sys.triggers tr
            JOIN sys.tables t ON tr.parent_id = t.object_id
            ORDER BY tr.name
        """
        rows = self.connector.fetch_all(sql)
        triggers = []
        for r in rows:
            timing = "INSTEAD OF" if r.get("is_instead_of_trigger") else "AFTER"
            triggers.append(
                Trigger(
                    name=r["trigger_name"],
                    table=r["table_name"],
                    timing=timing,
                    event=None,  # MSSQL'de tek trigger birden cok event icerebilir
                    statement=r.get("definition"),
                )
            )
        return triggers

    def discover_routines(self):
        sql = """
            SELECT o.name AS routine_name,
                   o.type_desc AS routine_type,
                   OBJECT_DEFINITION(o.object_id) AS definition
            FROM sys.objects o
            WHERE o.type IN ('P', 'FN', 'IF', 'TF')
            ORDER BY o.type_desc, o.name
        """
        rows = self.connector.fetch_all(sql)
        routines = []
        for r in rows:
            type_desc = (r["routine_type"] or "").upper()
            rtype = "PROCEDURE" if "PROC" in type_desc else "FUNCTION"
            routines.append(
                Routine(
                    name=r["routine_name"],
                    routine_type=rtype,
                    definition=r.get("definition"),
                )
            )
        return routines
