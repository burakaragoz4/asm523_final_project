import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # python-dotenv yoksa ortam degiskenleri yine de okunur
    pass

SOURCE_MYSQL = "mysql"
SOURCE_MSSQL = "mssql"
SUPPORTED_SOURCES = (SOURCE_MYSQL, SOURCE_MSSQL)
DEFAULT_PORTS = {SOURCE_MYSQL: 3306, SOURCE_MSSQL: 1433}


@dataclass
class SourceConfig:
    source_type: str
    host: str
    database: str
    username: str
    password: str
    port: int = None

    def __post_init__(self):
        self.source_type = self.source_type.lower().strip()
        if self.source_type not in SUPPORTED_SOURCES:
            raise ValueError(f"Desteklenmeyen kaynak tipi: '{self.source_type}'")
        if self.port is None:
            self.port = DEFAULT_PORTS[self.source_type]

    @property
    def safe_repr(self):
        # Sifreyi gostermeden baglanti bilgisini yaz
        return f"{self.source_type}://{self.username}@{self.host}:{self.port}/{self.database}"


@dataclass
class MongoConfig:
    uri: str = "mongodb://localhost:27017"
    database: str = "migrated_db"

    @property
    def safe_repr(self):
        return f"{self.uri}/{self.database}"


@dataclass
class AppConfig:
    source: SourceConfig
    mongo: MongoConfig
    batch_size: int = 1000
    drop_before: bool = False
    report_path: str = "docs/TEKNIK_RAPOR_OUTPUT.md"

    @classmethod
    def from_env(cls):
        source = SourceConfig(
            source_type=os.getenv("SOURCE_TYPE", SOURCE_MYSQL),
            host=os.getenv("SOURCE_HOST", "localhost"),
            port=_int_or_none(os.getenv("SOURCE_PORT")),
            database=os.getenv("SOURCE_DB", ""),
            username=os.getenv("SOURCE_USER", ""),
            password=os.getenv("SOURCE_PASSWORD", ""),
        )
        mongo = MongoConfig(
            uri=os.getenv("MONGO_URI", "mongodb://localhost:27017"),
            database=os.getenv("MONGO_DB", source.database or "migrated_db"),
        )
        return cls(
            source=source,
            mongo=mongo,
            batch_size=int(os.getenv("BATCH_SIZE", "1000")),
            drop_before=_bool(os.getenv("DROP_BEFORE", "false")),
        )


def _int_or_none(value):
    if value is None or value.strip() == "":
        return None
    return int(value)


def _bool(value):
    return str(value).strip().lower() in ("1", "true", "yes", "evet")
