import argparse
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from sql2mongo.config import AppConfig
from sql2mongo.orchestrator import run

def main():
    parser = argparse.ArgumentParser(description="MySQL/MSSQL veritabanini kesfedip MongoDB'ye aktarir.")
    parser.add_argument("--discover-only", action="store_true", help="Yalnizca kesif - analiz - rapor-  veri aktarma")
    parser.add_argument("--drop-before", action="store_true", help="Aktarimdan once hedef koleksiyonlari temizle")
    args = parser.parse_args()

    config = AppConfig.from_env()
    if args.drop_before:
        config.drop_before = True

    if not config.source.database:
        print("Veritabani adi belirtilmemis. .env icinde SOURCE_DB ayarlayin.", file=sys.stderr)
        return 2

    try:
        result = run(config, discover_only=args.discover_only)
    except Exception as exc:
        print(f"\n[CALISMA HATASI] {exc}", file=sys.stderr)
        return 1

    s = result.schema.summary()
    if result.stats is not None:
        print(f"Aktarilan belge : {result.stats.total_written}")
        print(f"Aktarim hatasi : {result.stats.total_errors}")
        
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
