"""The pure suite must fail before any unmarked MySQL connection opens."""
import pymysql
import pytest


def test_unmarked_mysql_connection_is_rejected():
    with pytest.raises(pytest.fail.Exception, match="Unmarked test attempted MySQL"):
        pymysql.connect()
