# MySQL baglantisi (PyMySQL)

from .base import SourceConnector


class MySQLConnector(SourceConnector):

    def connect(self):
        import pymysql
        from pymysql.cursors import DictCursor

        print(f"[BILGI] MySQL'e baglaniliyor: {self.config.safe_repr}")
        try:
            self._conn = pymysql.connect(
                host=self.config.host,
                port=self.config.port,
                user=self.config.username,
                password=self.config.password,
                database=self.config.database,
                charset="utf8mb4",
                cursorclass=DictCursor,
                connect_timeout=10,
            )
            print("[BILGI] MySQL baglantisi basarili.")
        except Exception as exc:
            print(f"[HATA] MySQL baglantisi basarisiz: {exc}")
            raise

    def fetch_all(self, query, params=None):
        with self._conn.cursor() as cur:
            cur.execute(query, params or ())
            return list(cur.fetchall())

    def iter_rows(self, query, params=None, batch_size=1000):
        # SSDictCursor = server-side cursor, buyuk tablolarda bellek dostu
        from pymysql.cursors import SSDictCursor

        cur = self._conn.cursor(SSDictCursor)
        try:
            cur.execute(query, params or ())
            while True:
                rows = cur.fetchmany(batch_size)
                if not rows:
                    break
                for row in rows:
                    yield row
        finally:
            cur.close()

    def quote_identifier(self, name):
        return "`" + name.replace("`", "``") + "`"
