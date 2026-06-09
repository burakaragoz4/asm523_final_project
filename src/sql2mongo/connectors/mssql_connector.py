# MSSQL baglantisi (pyodbc)

from .base import SourceConnector


# Sistemde hangi ODBC surucusu varsa onu kullaniriz
ODBC_DRIVERS = [
    "ODBC Driver 18 for SQL Server",
    "ODBC Driver 17 for SQL Server",
    "ODBC Driver 13 for SQL Server",
    "SQL Server",
]


class MSSQLConnector(SourceConnector):

    def connect(self):
        import pyodbc

        driver = self._pick_driver(pyodbc)
        print(f"[BILGI] MSSQL'e baglaniliyor: {self.config.safe_repr} (driver: {driver})")

        conn_str = (
            f"DRIVER={{{driver}}};"
            f"SERVER={self.config.host},{self.config.port};"
            f"DATABASE={self.config.database};"
            f"UID={self.config.username};"
            f"PWD={self.config.password};"
            f"TrustServerCertificate=yes;"
            f"Encrypt=optional;"
        )
        try:
            self._conn = pyodbc.connect(conn_str, timeout=10)
            print("[BILGI] MSSQL baglantisi basarili.")
        except Exception as exc:
            print(f"[HATA] MSSQL baglantisi basarisiz: {exc}")
            raise

    def _pick_driver(self, pyodbc):
        available = set(pyodbc.drivers())
        for drv in ODBC_DRIVERS:
            if drv in available:
                return drv
        return ODBC_DRIVERS[0]

    def fetch_all(self, query, params=None):
        cur = self._conn.cursor()
        try:
            cur.execute(query, params or ())
            if cur.description is None:
                return []
            columns = [c[0] for c in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]
        finally:
            cur.close()

    def iter_rows(self, query, params=None, batch_size=1000):
        cur = self._conn.cursor()
        try:
            cur.execute(query, params or ())
            if cur.description is None:
                return
            columns = [c[0] for c in cur.description]
            while True:
                rows = cur.fetchmany(batch_size)
                if not rows:
                    break
                for row in rows:
                    yield dict(zip(columns, row))
        finally:
            cur.close()

    def quote_identifier(self, name):
        return "[" + name.replace("]", "]]") + "]"
