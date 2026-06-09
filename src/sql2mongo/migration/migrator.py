# MySQL/MSSQL -> MongoDB veri aktarimi.
# Tekrar calistirilabilir (idempotent):
#   - PK varsa: PK degerinden _id uretip upsert yapariz, kayitlar cogalmaz.
#   - PK yoksa: koleksiyonu bosaltip yeniden yukleriz.

from dataclasses import dataclass, field

from .type_mapper import row_to_document


@dataclass
class TableMigrationStat:
    table: str
    collection: str
    source_rows: int = 0
    written: int = 0
    upserted: bool = False
    errors: int = 0
    indexes_created: int = 0
    note: str = ""


@dataclass
class MigrationStats:
    tables: list = field(default_factory=list)

    @property
    def total_written(self):
        return sum(t.written for t in self.tables)

    @property
    def total_errors(self):
        return sum(t.errors for t in self.tables)


class Migrator:

    def __init__(self, connector, config):
        self.connector = connector
        self.config = config
        self._client = None
        self._db = None

    def _connect_mongo(self):
        from pymongo import MongoClient

        print(f"[BILGI] MongoDB'ye baglaniliyor: {self.config.mongo.safe_repr}")
        self._client = MongoClient(self.config.mongo.uri, serverSelectionTimeoutMS=10000)
        self._client.admin.command("ping")  # baglanti gercekten kuruldu mu kontrol
        self._db = self._client[self.config.mongo.database]
        print("[BILGI] MongoDB baglantisi basarili.")

    def close(self):
        if self._client is not None:
            self._client.close()
            self._client = None

    def migrate(self, schema):
        self._connect_mongo()
        stats = MigrationStats()
        try:
            for table in schema.tables:
                stat = self._migrate_table(table)
                stats.tables.append(stat)
                print(f"[BILGI] Tablo '{table.name}' -> koleksiyon '{stat.collection}': "
                      f"{stat.written}/{stat.source_rows} satir yazildi (hata: {stat.errors})"
                      + (f" [{stat.note}]" if stat.note else ""))
        finally:
            self.close()
        print(f"[BILGI] Aktarim tamamlandi. Toplam yazilan: {stats.total_written}, "
              f"toplam hata: {stats.total_errors}")
        return stats

    def _migrate_table(self, table):
        coll_name = table.name
        stat = TableMigrationStat(table=table.name, collection=coll_name, source_rows=table.row_count)
        collection = self._db[coll_name]

        has_pk = bool(table.primary_key)

        if has_pk:
            stat.upserted = True
            stat.note = f"PK upsert (_id = {'+'.join(table.primary_key)})"
        else:
            # PK yok -> idempotanlik icin koleksiyonu bosalt
            collection.delete_many({})
            stat.note = "PK yok; koleksiyon bosaltilip yeniden yuklendi"
            print(f"[UYARI] Tablo '{table.name}' primary key icermiyor; "
                  "koleksiyon bosaltilip yeniden yuklendi.")

        self._stream_and_write(table, collection, stat, has_pk)
        stat.indexes_created = self._create_indexes(table, collection)
        return stat

    def _stream_and_write(self, table, collection, stat, has_pk):
        from pymongo import ReplaceOne, InsertOne
        from pymongo.errors import BulkWriteError

        q = self.connector.quote_identifier
        prefix = f"{q(table.schema)}." if table.schema else ""
        select_sql = f"SELECT * FROM {prefix}{q(table.name)}"

        batch = []
        batch_size = self.config.batch_size

        def flush():
            if not batch:
                return
            try:
                collection.bulk_write(batch, ordered=False)
                stat.written += len(batch)
            except BulkWriteError as bwe:
                # Bazi belgeler yazilmis olabilir; basarili sayilari topla
                n_ok = (bwe.details.get("nInserted", 0)
                        + bwe.details.get("nUpserted", 0)
                        + bwe.details.get("nModified", 0))
                stat.written += n_ok
                errs = bwe.details.get("writeErrors", [])
                stat.errors += len(errs)
                print(f"[HATA] Tablo '{table.name}' toplu yazimda {len(errs)} hata: {errs[:3]}")
            batch.clear()

        try:
            for row in self.connector.iter_rows(select_sql, batch_size=batch_size):
                doc = row_to_document(row)
                if has_pk:
                    _id = self._build_id(table, doc)
                    doc["_id"] = _id
                    batch.append(ReplaceOne({"_id": _id}, doc, upsert=True))
                else:
                    batch.append(InsertOne(doc))
                if len(batch) >= batch_size:
                    flush()
            flush()
        except Exception as exc:
            stat.errors += 1
            print(f"[HATA] Tablo '{table.name}' okunurken/yazilirken hata: {exc}")

    def _build_id(self, table, doc):
        # Tekil PK -> degerin kendisi; bilesik PK -> {kolon: deger}
        pk = table.primary_key
        if len(pk) == 1:
            return doc.get(pk[0])
        return {col: doc.get(col) for col in pk}

    def _create_indexes(self, table, collection):
        from pymongo import ASCENDING

        created = 0
        for idx in table.indexes:
            if idx.is_primary:
                continue  # _id zaten benzersiz
            try:
                keys = [(c, ASCENDING) for c in idx.columns]
                collection.create_index(keys, unique=idx.is_unique, name=f"src_{idx.name}"[:120])
                created += 1
            except Exception as exc:
                print(f"[UYARI] Tablo '{table.name}' indeks '{idx.name}' olusturulamadi: {exc}")
        return created
