# Kesfedilen sema yapisini tutan veri siniflari (veritabanindan bagimsiz).
# MySQL/MSSQL kesif modulleri bu siniflari doldurur; analiz, aktarim ve
# raporlama da yalnizca bunlari kullanir.

from dataclasses import dataclass, field


@dataclass
class Column:
    name: str
    data_type: str
    is_nullable: bool = True
    default: str = None
    is_primary_key: bool = False
    is_auto_increment: bool = False
    char_max_length: int = None
    numeric_precision: int = None
    numeric_scale: int = None
    ordinal_position: int = 0
    comment: str = None


@dataclass
class ForeignKey:
    name: str
    columns: list
    ref_table: str
    ref_columns: list
    on_update: str = None
    on_delete: str = None


@dataclass
class Index:
    name: str
    columns: list
    is_unique: bool = False
    is_primary: bool = False
    index_type: str = None


@dataclass
class Constraint:
    name: str
    constraint_type: str
    definition: str = None
    columns: list = field(default_factory=list)


@dataclass
class Trigger:
    name: str
    table: str
    timing: str = None
    event: str = None
    statement: str = None


@dataclass
class Routine:
    name: str
    routine_type: str
    definition: str = None
    return_type: str = None
    parameters: list = field(default_factory=list)


@dataclass
class Table:
    name: str
    schema: str = None
    columns: list = field(default_factory=list)
    primary_key: list = field(default_factory=list)
    foreign_keys: list = field(default_factory=list)
    indexes: list = field(default_factory=list)
    constraints: list = field(default_factory=list)
    triggers: list = field(default_factory=list)
    row_count: int = 0
    comment: str = None

    @property
    def qualified_name(self):
        return f"{self.schema}.{self.name}" if self.schema else self.name

    def column(self, name):
        for col in self.columns:
            if col.name == name:
                return col
        return None


@dataclass
class DatabaseSchema:
    database_name: str
    source_type: str  # mysql yada mssql
    tables: list = field(default_factory=list)
    routines: list = field(default_factory=list)
    triggers: list = field(default_factory=list)
    discovered_at: str = None

    def table(self, name):
        for tbl in self.tables:
            if tbl.name == name:
                return tbl
        return None

    @property
    def total_columns(self):
        return sum(len(t.columns) for t in self.tables)

    @property
    def total_foreign_keys(self):
        return sum(len(t.foreign_keys) for t in self.tables)

    @property
    def total_indexes(self):
        return sum(len(t.indexes) for t in self.tables)

    @property
    def total_constraints(self):
        return sum(len(t.constraints) for t in self.tables)

    @property
    def total_triggers(self):
        return len(self.triggers)

    @property
    def total_rows(self):
        return sum(t.row_count for t in self.tables)

    def summary(self):
        return {
            "tablolar": len(self.tables),
            "kolonlar": self.total_columns,
            "foreign_keys": self.total_foreign_keys,
            "indexler": self.total_indexes,
            "constraintler": self.total_constraints,
            "triggerlar": self.total_triggers,
            "routinelar": len(self.routines),
            "toplam_satir": self.total_rows,
        }
