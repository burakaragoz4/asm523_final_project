
## Nasıl çalışıyor

`.env` dosyasındaki bağlantı bilgileriyle başlıyor ve şu sırayı izliyor:

1. Kaynağa bağlanıyor (MySQL ya da MSSQL).
2. Veritabanındaki tüm yapıları çıkarıyor.
3. Her yapının MongoDB karşılığını belirliyor.
4. Veriyi MongoDB'ye taşıyor.
5. Sonunda teknik raporu üretiyor.

## Kurulum

```bash

python3 -m venv .venv
source .venv/bin/activate        # Windows'ta: .venv\Scripts\activate
pip install -r requirements.txt
```

## Yapılandırma

`.env.example` dosyasını `.env` olarak kopyalayıp kendi bilgilerinizi giriniz

## Çalıştırma

```bash
python main.py                 # tam aktarım (keşif + analiz + veri + rapor)
python main.py --discover-only # veriyi taşımadan sadece keşif + analiz + rapor
python main.py --drop-before   # aktarımdan önce MongoDB koleksiyonlarını temizler
```

Çalıştırınca veri MongoDB'ye gidiyor, teknik rapor da `docs/TEKNIK_RAPOR_OUTPUT.md` dosyasına yazılıyor.

## Elinde veritabanı yoksa (Docker)

Test için hazır bir veritabanın yoksa örnek şemayla deneyebilirsin:

```bash
docker compose up -d mysql mongo    # MySQL + MongoDB ayağa kalkar, örnek şema otomatik yüklenir
python main.py
```

`sample_data/` klasöründe hem MySQL hem MSSQL için örnek veritabanları var. Bu şemalara bilerek tablo, ilişki, trigger, stored procedure, constraint ve index koydum ki aracın bunların hepsiyle ne yaptığını görebilesin.


## SQL ve MongoDB karşılıkları

Foreign key ve trigger gibi yapıların neden tam karşılanamadığını `docs/TEKNIK_RAPOR.md` içinde daha ayrıntılı anlattım.