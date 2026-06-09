from dataclasses import dataclass, field
from enum import Enum

class MappingStatus(str, Enum):
    CONVERTED = "DONUSTURULDU"          # Otomatik ve birebir aktarilir
    PARTIAL = "KISMEN"                  # Aktarilir ama anlam/davranis tam korunmaz
    NOT_CONVERTED = "DONUSTURULEMEZ"    # MongoDB'de dogrudan karsiligi yok


@dataclass
class MappingResult:
    component_type: str        # "Tablo", "Kolon", "Foreign Key" ...
    source_name: str           # Kaynaktaki adi
    mongo_equivalent: str      # MongoDB karsiligi (ozet)
    status: MappingStatus
    rationale: str             # Teknik gerekce / aciklama
    recommendation: str = ""   # Donusturulemeyenler icin onerilen cozum

    @property
    def is_converted(self):
        return self.status == MappingStatus.CONVERTED


@dataclass
class AnalysisReport:
    results: list = field(default_factory=list)
    # collection_name -> tablo (migration asamasinda kullanilir)
    collection_map: dict = field(default_factory=dict)

    def add(self, r):
        self.results.append(r)

    @property
    def converted(self):
        return [r for r in self.results if r.status == MappingStatus.CONVERTED]

    @property
    def partial(self):
        return [r for r in self.results if r.status == MappingStatus.PARTIAL]

    @property
    def not_converted(self):
        return [r for r in self.results if r.status == MappingStatus.NOT_CONVERTED]


# Semayi analiz edip her yapinin MongoDB karsiligini cikarir
class MongoMapper:

    def analyze(self, schema):
        report = AnalysisReport()

        for table in schema.tables:
            self._analyze_table(table, report)

        # Sema genelindeki yapilar: trigger'lar ve routine'lar
        for trg in schema.triggers:
            report.add(self._analyze_trigger(trg))
        for routine in schema.routines:
            report.add(self._analyze_routine(routine))

        return report

    def _analyze_table(self, table, report):
        # Her tablo -> bir MongoDB koleksiyonu
        coll = table.name
        report.collection_map[coll] = table.name
        report.add(
            MappingResult(
                component_type="Tablo",
                source_name=table.qualified_name,
                mongo_equivalent=f"Koleksiyon: {coll}",
                status=MappingStatus.CONVERTED,
                rationale="Iliskisel tablo dogrudan bir MongoDB koleksiyonuna eslenir. "
                "Her satir bir BSON belgesine donusur.",
            )
        )

        # Kolonlar -> belge alanlari
        for col in table.columns:
            report.add(self._analyze_column(table, col))

        # Primary key -> _id / benzersiz indeks
        if table.primary_key:
            single = len(table.primary_key) == 1
            report.add(
                MappingResult(
                    component_type="Primary Key",
                    source_name=f"{table.name}({', '.join(table.primary_key)})",
                    mongo_equivalent="_id alani"
                    if single
                    else "Bilesik benzersiz indeks (compound unique index)",
                    status=MappingStatus.CONVERTED,
                    rationale=(
                        "Tekil PK degeri belgenin _id alanina eslenebilir."
                        if single
                        else "Bilesik PK, birden cok alanli benzersiz indekse eslenir; "
                        "_id ayri otomatik ObjectId olarak kalir."
                    ),
                )
            )

        # Foreign key'ler
        for fk in table.foreign_keys:
            report.add(
                MappingResult(
                    component_type="Foreign Key",
                    source_name=fk.name,
                    mongo_equivalent="Referans alani (manuel referans) veya gomulu belge",
                    status=MappingStatus.PARTIAL,
                    rationale="MongoDB referans butunlugunu (FK kisitini) motor seviyesinde "
                    "zorlamaz. Iliski, referans alani olarak korunur ancak ON DELETE/UPDATE "
                    "davranisi otomatik uygulanmaz.",
                    recommendation="Iliskili veriyi ya gomulu belge (embedding) olarak modelleyin, "
                    "ya da referans (referencing) tutup butunlugu uygulama katmaninda / "
                    "$lookup ile saglayin. Kaskad davranislari icin uygulama mantigi yazin.",
                )
            )

        # Index'ler
        for idx in table.indexes:
            self._analyze_index(table, idx, report)

        # Constraint'ler
        for c in table.constraints:
            report.add(self._analyze_constraint(table, c))

    def _analyze_column(self, table, col):
        bson = _sql_type_to_bson(col.data_type)
        return MappingResult(
            component_type="Kolon",
            source_name=f"{table.name}.{col.name} ({col.data_type})",
            mongo_equivalent=f"Alan: {col.name} -> {bson}",
            status=MappingStatus.CONVERTED,
            rationale=f"SQL '{col.data_type}' tipi BSON '{bson}' tipine eslenir.",
        )

    def _analyze_index(self, table, idx, report):
        if idx.is_primary:
            return  # PK ayrica ele alindi
        report.add(
            MappingResult(
                component_type="Index",
                source_name=idx.name,
                mongo_equivalent=("Benzersiz indeks" if idx.is_unique else "Indeks")
                + f" ({', '.join(idx.columns)})",
                status=MappingStatus.CONVERTED,
                rationale="MongoDB createIndex ile birebir karsilik bulur; "
                "benzersizlik unique:true ile korunur.",
            )
        )

    def _analyze_constraint(self, table, c):
        ctype = c.constraint_type.upper()
        if ctype == "CHECK":
            return MappingResult(
                component_type="Constraint (CHECK)",
                source_name=c.name,
                mongo_equivalent="JSON Schema Validation ($jsonSchema)",
                status=MappingStatus.PARTIAL,
                rationale="CHECK kisitlari MongoDB'de motor icinde birebir ifade edilemez; "
                "ancak cogu kosul koleksiyon seviyesinde JSON Schema dogrulayicisina cevrilebilir.",
                recommendation="Koleksiyona $jsonSchema validator ekleyin veya kosulu uygulama "
                "katmaninda zorunlu kilin. Karmasik CHECK ifadeleri icin uygulama dogrulamasi onerilir.",
            )
        if ctype in ("UNIQUE",):
            return MappingResult(
                component_type="Constraint (UNIQUE)",
                source_name=c.name,
                mongo_equivalent="Benzersiz indeks (unique index)",
                status=MappingStatus.CONVERTED,
                rationale="UNIQUE kisiti MongoDB benzersiz indeksi ile birebir karsilanir.",
            )
        if ctype == "DEFAULT":
            return MappingResult(
                component_type="Constraint (DEFAULT)",
                source_name=c.name,
                mongo_equivalent="Uygulama/aktarim katmaninda varsayilan deger",
                status=MappingStatus.PARTIAL,
                rationale="MongoDB sema seviyesinde otomatik varsayilan deger uygulamaz.",
                recommendation="Varsayilan degeri aktarim sirasinda veya uygulama modelinde atayin.",
            )
        # PRIMARY KEY / diger -> bilgilendirme
        return MappingResult(
            component_type=f"Constraint ({ctype})",
            source_name=c.name,
            mongo_equivalent="Indeks/_id ile karsilanir",
            status=MappingStatus.CONVERTED,
            rationale="PK/benzersizlik kisitlari indeks mekanizmasiyla saglanir.",
        )

    # --- Sema seviyesi: trigger ve routine ---

    def _analyze_trigger(self, trg):
        return MappingResult(
            component_type="Trigger",
            source_name=f"{trg.name} ({trg.table})",
            mongo_equivalent="Change Streams / uygulama olay mantigi",
            status=MappingStatus.NOT_CONVERTED,
            rationale="MongoDB'de SQL trigger'larina birebir karsilik gelen, veri degisiminde "
            "otomatik calisan sunucu-tarafi trigger yoktur.",
            recommendation="Trigger mantigini su yollarla tasiyin: (1) MongoDB Change Streams ile "
            "degisiklikleri dinleyip tepki veren bir servis, (2) uygulama katmaninda ilgili "
            "yazma islemine eklenen mantik, veya (3) Atlas kullaniliyorsa Atlas Triggers.",
        )

    def _analyze_routine(self, routine):
        kind = "Stored Procedure" if routine.routine_type == "PROCEDURE" else "Function"
        return MappingResult(
            component_type=kind,
            source_name=routine.name,
            mongo_equivalent="Aggregation Pipeline / uygulama servisi",
            status=MappingStatus.NOT_CONVERTED,
            rationale="MongoDB, SQL stored procedure/function'larini calistiran bir motor "
            "barindirmaz (sunucu tarafi JS calistirma onerilmez/kisitlidir).",
            recommendation="Sorgu/raporlama amacli ise Aggregation Pipeline'a cevirin; is mantigi "
            "iceriyorsa uygulama katmaninda bir servis/fonksiyon olarak yeniden yazin.",
        )


# --- SQL -> BSON tip eslemesi (analiz ve migration ortak kullanir) ---

_BSON_TYPE_MAP = {
    # Tam sayilar
    "tinyint": "int (32-bit)",
    "smallint": "int (32-bit)",
    "mediumint": "int (32-bit)",
    "int": "int (32-bit)",
    "integer": "int (32-bit)",
    "bigint": "long (64-bit)",
    # Ondalik / kayan nokta
    "decimal": "decimal128",
    "numeric": "decimal128",
    "money": "decimal128",
    "smallmoney": "decimal128",
    "float": "double",
    "double": "double",
    "real": "double",
    # Metin
    "char": "string",
    "varchar": "string",
    "nchar": "string",
    "nvarchar": "string",
    "text": "string",
    "tinytext": "string",
    "mediumtext": "string",
    "longtext": "string",
    "ntext": "string",
    "enum": "string",
    "set": "array<string>",
    # Tarih/zaman
    "date": "date",
    "datetime": "date",
    "datetime2": "date",
    "smalldatetime": "date",
    "timestamp": "date",
    "time": "string",
    "year": "int (32-bit)",
    # Boolean
    "bit": "bool",
    "boolean": "bool",
    "bool": "bool",
    # Ikili
    "binary": "binData",
    "varbinary": "binData",
    "blob": "binData",
    "tinyblob": "binData",
    "mediumblob": "binData",
    "longblob": "binData",
    "image": "binData",
    # Ozel
    "json": "object/array",
    "uniqueidentifier": "string (UUID)",
    "xml": "string",
}


def _sql_type_to_bson(sql_type):
    return _BSON_TYPE_MAP.get(sql_type.lower().strip(), "string (varsayilan)")
