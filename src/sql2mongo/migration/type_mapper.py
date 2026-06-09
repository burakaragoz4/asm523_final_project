# SQL satir degerlerini MongoDB'nin (BSON) saklayabilecegi tiplere cevirir.
# Cogu deger zaten uygun gelir; burada sadece BSON'un dogrudan tutamadigi
# tipleri (Decimal, bytes, date, set ...) duzeltiyoruz.

import datetime
import decimal
import uuid


def to_bson_value(value):
    if value is None:
        return None

    # Decimal -> Decimal128 (ondalik kesinlik korunsun)
    if isinstance(value, decimal.Decimal):
        from bson.decimal128 import Decimal128
        return Decimal128(value)

    # bytes -> Binary
    if isinstance(value, (bytes, bytearray)):
        from bson.binary import Binary
        return Binary(bytes(value))

    # UUID -> string
    if isinstance(value, uuid.UUID):
        return str(value)

    # date (saatsiz) -> datetime (BSON sadece datetime saklar)
    if isinstance(value, datetime.date) and not isinstance(value, datetime.datetime):
        return datetime.datetime(value.year, value.month, value.day)

    # time -> string (BSON'da time tipi yok)
    if isinstance(value, datetime.time):
        return value.isoformat()

    # MySQL TIME bazen timedelta gelir -> string
    if isinstance(value, datetime.timedelta):
        return str(value)

    # MySQL SET tipi -> liste
    if isinstance(value, set):
        return list(value)

    return value


def row_to_document(row):
    return {key: to_bson_value(val) for key, val in row.items()}
