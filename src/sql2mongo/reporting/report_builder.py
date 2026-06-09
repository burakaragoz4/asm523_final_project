from datetime import datetime
from ..analysis.mongo_mapper import MappingStatus

class ReportBuilder:
    def __init__(self, schema, analysis, migration_stats=None):
        self.schema = schema
        self.analysis = analysis
        self.stats = migration_stats

    def build(self):
        parts = [
            self._header(),
            self._section_1_discovery(),
            self._section_2_objects(),
            self._section_3_mongo_model(),
            self._section_4_converted(),
            self._section_5_not_converted(),
            self._section_6_problems(),
        ]
        return "\n\n".join(parts) + "\n"

    def save(self, path):
        import os

        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.build())

    # --- Baslik ---

    def _header(self):
        s = self.schema
        return (
            f"# Teknik Rapor — SQL'den MongoDB'ye Veri Aktarimi\n\n"
            f"**ASM523 Ileri Veritabani Yonetim Sistemleri — Final Proje**\n\n"
            f"| | |\n|---|---|\n"
            f"| Kaynak veritabani tipi | `{s.source_type.upper()}` |\n"
            f"| Veritabani adi | `{s.database_name}` |\n"
            f"| Kesif zamani | {s.discovered_at or '-'} |\n"
            f"| Rapor uretim zamani | {datetime.now().isoformat(timespec='seconds')} |\n"
        )

    # --- 1. Kesif sureci ---

    def _section_1_discovery(self):
        return (
            "## 1. Veritabani Kesif Sureci\n\n"
            "Program sadece baglanti bilgilerini (Host/IP, Port, Database Name, "
            "Username, Password) kullanarak veritabanina baglanir. Semayi onceden bilmez; "
            "tum yapiyi calisma aninda kendisi cikarir.\n\n"
            "Kesif su adimlarla yapilir:\n\n"
            "1. **Baglanti:** `SOURCE_TYPE` degerine gore uygun surucu secilir "
            "(MySQL icin PyMySQL, MSSQL icin pyodbc).\n"
            "2. **Tablolar:** Sistem tablolari sorgulanarak tablo listesi alinir "
            "(MySQL: `information_schema.TABLES`, MSSQL: `sys.tables`).\n"
            "3. **Tablo detaylari:** Her tablo icin kolonlar, primary key, foreign key, "
            "indeksler, constraint'ler ve satir sayisi okunur.\n"
            "4. **Diger nesneler:** Trigger'lar ve stored procedure / function'lar "
            "veritabani genelinde listelenir.\n"
            "5. **Toplama:** Bulunan her sey `DatabaseSchema` adli ortak bir yapida "
            "toplanir. Analiz, aktarim ve raporlama adimlari bu yapiyi kullanir.\n"
        )

    # --- 2. Tespit edilen nesneler ---

    def _section_2_objects(self):
        s = self.schema
        summary = s.summary()
        lines = [
            "## 2. Tespit Edilen Nesnelerin Listesi\n",
            "### Ozet\n",
            "| Nesne tipi | Adet |",
            "|---|---|",
            f"| Tablolar | {summary['tablolar']} |",
            f"| Kolonlar | {summary['kolonlar']} |",
            f"| Primary Key'ler | {sum(1 for t in s.tables if t.primary_key)} |",
            f"| Foreign Key'ler | {summary['foreign_keys']} |",
            f"| Index'ler | {summary['indexler']} |",
            f"| Constraint'ler | {summary['constraintler']} |",
            f"| Trigger'lar | {summary['triggerlar']} |",
            f"| Stored Procedure / Function | {summary['routinelar']} |",
            f"| Toplam satir (veri) | {summary['toplam_satir']} |",
            "",
            "### Tablo Detaylari\n",
        ]
        for t in s.tables:
            lines.append(f"#### `{t.qualified_name}`  ({t.row_count} satir)\n")
            lines.append("| Kolon | Tip | Null? | PK | Oto.Artan |")
            lines.append("|---|---|---|---|---|")
            for c in t.columns:
                lines.append(
                    f"| {c.name} | {c.data_type} | "
                    f"{'EVET' if c.is_nullable else 'HAYIR'} | "
                    f"{'PK' if c.is_primary_key else ''} | "
                    f"{'AUTO' if c.is_auto_increment else ''} |"
                )
            if t.primary_key:
                lines.append(f"\n- **Primary Key:** {', '.join(t.primary_key)}")
            for fk in t.foreign_keys:
                lines.append(
                    f"- **Foreign Key** `{fk.name}`: "
                    f"({', '.join(fk.columns)}) → {fk.ref_table}({', '.join(fk.ref_columns)})"
                )
            for idx in t.indexes:
                kind = "UNIQUE " if idx.is_unique else ""
                lines.append(f"- **Index** `{idx.name}`: {kind}({', '.join(idx.columns)})")
            for c in t.constraints:
                extra = f" — `{c.definition}`" if c.definition else ""
                lines.append(f"- **Constraint** `{c.name}` ({c.constraint_type}){extra}")
            for trg in t.triggers:
                lines.append(
                    f"- **Trigger** `{trg.name}`: {trg.timing or ''} {trg.event or ''}"
                )
            lines.append("")

        if s.triggers:
            lines.append("### Trigger'lar\n")
            lines.append("| Ad | Tablo | Zamanlama | Olay |")
            lines.append("|---|---|---|---|")
            for trg in s.triggers:
                lines.append(
                    f"| {trg.name} | {trg.table} | {trg.timing or '-'} | {trg.event or '-'} |"
                )
            lines.append("")

        if s.routines:
            lines.append("### Stored Procedure / Function'lar\n")
            lines.append("| Ad | Tip |")
            lines.append("|---|---|")
            for r in s.routines:
                lines.append(f"| {r.name} | {r.routine_type} |")
            lines.append("")

        return "\n".join(lines)

    # --- 3. MongoDB veri modeli ---

    def _section_3_mongo_model(self):
        lines = [
            "## 3. MongoDB Veri Modeli\n",
            "Kullanilan model basittir: **her tablo bir koleksiyona**, **her satir bir BSON "
            "belgesine** donusur.\n",
            "| Kaynak tablo | MongoDB koleksiyonu | _id stratejisi |",
            "|---|---|---|",
        ]
        for t in self.schema.tables:
            if not t.primary_key:
                id_strat = "Otomatik ObjectId (PK yok)"
            elif len(t.primary_key) == 1:
                id_strat = f"PK '{t.primary_key[0]}' → _id"
            else:
                id_strat = f"Bilesik PK ({'+'.join(t.primary_key)}) → _id (alt-belge)"
            lines.append(f"| {t.qualified_name} | {t.name} | {id_strat} |")
        lines.append("")
        lines.append(
            "**Iliskiler:** Foreign key iliskileri belgede referans alani olarak tutulur. "
            "Genel kural olarak; birlikte sik okunan ve birbirine ait veriler **gomulu belge "
            "(embedding)** ile, bagimsiz veya cok-cok iliskiler ise **referans + `$lookup`** "
            "ile modellenebilir.\n"
        )
        lines.append(
            "**Indeksler:** Kaynaktaki indeksler MongoDB tarafinda `createIndex` ile tekrar "
            "olusturulur. Benzersiz indeksler `unique:true` ile korunur.\n"
        )
        return "\n".join(lines)

    # --- 4. Donusturulen yapilar ---

    def _section_4_converted(self):
        return self._mapping_table(
            "## 4. Donusturulen Yapilar\n\n"
            "Asagidaki yapilar MongoDB'ye tam veya kismi olarak aktarilmistir.\n",
            [r for r in self.analysis.results
             if r.status in (MappingStatus.CONVERTED, MappingStatus.PARTIAL)],
            include_status=True,
        ) + self._migration_stats_block()

    # --- 5. Donusturulemeyen yapilar ---

    def _section_5_not_converted(self):
        rows = self.analysis.not_converted
        if not rows:
            return (
                "## 5. Donusturulemeyen Yapilar ve Gerekceleri\n\n"
                "Bu veritabaninda MongoDB'ye birebir aktarilamayan bir yapi "
                "(trigger, stored procedure, function) bulunmamaktadir.\n"
            )
        lines = [
            "## 5. Donusturulemeyen Yapilar ve Gerekceleri\n",
            "Asagidaki yapilarin MongoDB tarafinda dogrudan bir karsiligi yoktur. "
            "Her biri icin nedeni ve onerilen cozum yolu belirtilmistir.\n",
            "| Tip | Kaynak | Teknik Gerekce | Onerilen Cozum |",
            "|---|---|---|---|",
        ]
        for r in rows:
            lines.append(
                f"| {r.component_type} | `{r.source_name}` | "
                f"{_clean(r.rationale)} | {_clean(r.recommendation)} |"
            )
        lines.append("")
        return "\n".join(lines)

    # --- 6. Problemler ve cozum onerileri ---

    def _section_6_problems(self):
        return (
            "## 6. Karsilasilan Problemler ve Cozum Onerileri\n\n"
            "| Problem | Cozum / Yaklasim |\n|---|---|\n"
            "| **Foreign key (referans butunlugu)**: MongoDB FK kisitini kendisi zorlamaz. | "
            "Iliski belgede referans olarak tutulur; butunluk uygulama tarafinda veya `$lookup` "
            "ile saglanir. |\n"
            "| **CHECK constraint**: MongoDB'de dogrudan karsiligi yok. | Koleksiyona "
            "`$jsonSchema` dogrulama kurali eklenir; karmasik kontroller uygulamada yapilir. |\n"
            "| **Trigger**: Sunucu tarafinda otomatik tetikleyici yok. | Change Streams, "
            "uygulama mantigi veya Atlas Triggers ile cozulur. |\n"
            "| **Stored Procedure / Function**: Calistirma ortami yok. | Sorgu amacli olanlar "
            "Aggregation Pipeline'a, is mantigi iceren olanlar uygulama koduna tasinir. |\n"
            "| **DECIMAL hassasiyeti**: float'a cevirince deger kaybi olur. | `bson.Decimal128` "
            "kullanilarak ondalik hassasiyet korunur. |\n"
            "| **DATE/TIME tipleri**: BSON sadece datetime saklar. | `date` gece yarisi "
            "datetime'a, `time` ise metne (ISO string) cevrilir. |\n"
            "| **Buyuk tablolar / bellek**: Tabloyu komple bellege almak risklidir. | Veriler "
            "cursor ile parca parca okunur ve toplu (`bulk_write`) yazilir. |\n"
            "| **Tekrar calistirma**: Ayni kaydin mukerrer eklenmesi riski. | PK varsa sabit "
            "`_id` ile `upsert` yapilir; PK yoksa koleksiyon bosaltilip bastan yuklenir. |\n"
            "| **Yazma hatalari**: Toplu yazimda bazi belgeler hata verebilir. | `ordered=False` "
            "ile islem durmadan devam eder, hatalar loglanip raporda sayilir. |\n"
        )

    # --- Yardimcilar ---

    def _mapping_table(self, title, rows, include_status):
        lines = [title, "| Tip | Kaynak | MongoDB Karsiligi | Durum |",
                 "|---|---|---|---|"]
        for r in rows:
            lines.append(
                f"| {r.component_type} | `{r.source_name}` | "
                f"{_clean(r.mongo_equivalent)} | {r.status.value} |"
            )
        lines.append("")
        return "\n".join(lines)

    def _migration_stats_block(self):
        if self.stats is None:
            return ""
        lines = [
            "\n### Aktarim Istatistikleri\n",
            "| Tablo | Koleksiyon | Kaynak satir | Yazilan | Indeks | Hata | Not |",
            "|---|---|---|---|---|---|---|",
        ]
        for s in self.stats.tables:
            lines.append(
                f"| {s.table} | {s.collection} | {s.source_rows} | {s.written} | "
                f"{s.indexes_created} | {s.errors} | {s.note} |"
            )
        lines.append(
            f"\n**Toplam yazilan belge:** {self.stats.total_written} — "
            f"**Toplam hata:** {self.stats.total_errors}\n"
        )
        return "\n".join(lines)


def _clean(text):
    # Metni tek satira getirir ki markdown tablosunda duzgun gorunsun.
    if not text:
        return "-"
    return text.replace("\n", " ").replace("|", "\\|").strip()
