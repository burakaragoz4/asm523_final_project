# MySQL ve MSSQL konnektorleri icin ortak taban sinif.
# Discovery ve migration sadece bu arayuzu kullanir, hangi veritabani oldugunu bilmez.

import abc


class SourceConnector(abc.ABC):

    def __init__(self, config):
        self.config = config
        self._conn = None

    @abc.abstractmethod
    def connect(self):
        pass

    def close(self):
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception as exc:
                print(f"[UYARI] Baglanti kapatilirken hata: {exc}")
            self._conn = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    @abc.abstractmethod
    def fetch_all(self, query, params=None):
        # Sorguyu calistirir, tum satirlari sozluk listesi olarak doner
        pass

    @abc.abstractmethod
    def iter_rows(self, query, params=None, batch_size=1000):
        # Sonucu satir satir doner (buyuk tablolarda bellek tasmasin diye)
        pass

    @abc.abstractmethod
    def quote_identifier(self, name):
        # Tablo/kolon adini guvenli sekilde tirnaklar
        pass
