from dataclasses import dataclass
from .analysis.mongo_mapper import MongoMapper
from .connectors import create_connector
from .discovery import create_discovery
from .migration import Migrator
from .reporting import ReportBuilder

@dataclass
class RunResult:
    schema: object
    analysis: object
    stats: object
    report_path: str

def run(config, discover_only=False):
    # discover_only=True ise sadece kesif + analiz + rapor yapilir, veri aktarilmaz
    stats = None
    connector = create_connector(config.source)
    try:
        connector.connect()
        discovery = create_discovery(connector)
        schema = discovery.discover()
        analysis = MongoMapper().analyze(schema)

        if not discover_only:
            migrator = Migrator(connector, config)
            stats = migrator.migrate(schema)
    finally:
        connector.close()

    builder = ReportBuilder(schema, analysis, stats)
    builder.save(config.report_path)
    print(f"Teknik rapor olusturuldu -> {config.report_path}")

    return RunResult(schema=schema, analysis=analysis, stats=stats, report_path=config.report_path)
