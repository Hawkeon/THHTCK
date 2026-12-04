"""Configuration precedence, frozen child environment and real endpoint checks."""
from contextlib import contextmanager
from dataclasses import replace
import os
import subprocess

import pytest
import yaml

from etl.config import PROJECT_ROOT, load_settings
from etl.db import target_connection
from etl.errors import ConfigError
from scripts import acceptance_runtime as runtime
from scripts.acceptance import _run, _write_temp_config


def test_all_children_receive_resolved_config_and_database(tmp_path, monkeypatch):
    base = load_settings()
    settings = replace(base, db=replace(base.db, port=13319, password="synthetic-secret"))
    monkeypatch.setenv("MYSQL_PORT", "3306")
    monkeypatch.setenv("ETL_CONFIG", "conflicting-environment.yaml")
    calls = []
    def fake(cmd, **kwargs):
        calls.append((cmd, kwargs["env"]))
        return subprocess.CompletedProcess(cmd,0,"","")
    monkeypatch.setattr(subprocess,"run",fake)
    explicit = tmp_path/"selected.yaml"
    with runtime.runtime_environment(settings,explicit):
        for args in (["-m","etl","run"],["-m","etl","trace"],["-m","etl","dq-trend"],["-m","pytest","tests"]):
            _run(["python",*args])
    assert len(calls)==4
    assert all(env["MYSQL_PORT"]=="13319" and env["ETL_CONFIG"]==str(explicit) and env["MYSQL_PASSWORD"]=="synthetic-secret" for _,env in calls)
    assert all("synthetic-secret" not in " ".join(cmd) for cmd,_ in calls)
    assert os.environ["MYSQL_PORT"]=="3306" and runtime.SUBPROCESS_ENV.get() is None


@pytest.mark.parametrize("section", ["db","mysql","database","MYSQL_PORT"])
def test_yaml_database_config_is_rejected_instead_of_ignored(tmp_path,section):
    path=tmp_path/"bad.yaml";path.write_text(yaml.safe_dump({section:{"port":13319}}),encoding="utf-8")
    with pytest.raises(ConfigError,match="unsupported"):
        runtime.validate_config(path)


def test_generated_config_preserves_rules_and_absolute_source(tmp_path):
    source=PROJECT_ROOT/"config/etl.yaml"
    result=_write_temp_config(source,tmp_path/"persistent",tmp_path)
    raw=yaml.safe_load(result.read_text(encoding="utf-8"))
    original=yaml.safe_load(source.read_text(encoding="utf-8"))
    assert raw["rules"]==original["rules"]
    assert all(raw[key] == original[key] for key in ('dq','batch','incremental'))
    assert raw["paths"]["student_csv"]==str(load_settings(source).paths.student_csv)
    assert raw["paths"]["artifacts_dir"]==str(tmp_path/"persistent")


def test_runtime_requires_explicit_database_ownership(monkeypatch):
    monkeypatch.delenv("ETL_TEST_ISOLATED",raising=False)
    with pytest.raises(ConfigError,match="exclusively owned"):
        runtime.verify_runtime(load_settings())


def test_socket_port_is_verified_not_just_settings(monkeypatch):
    monkeypatch.setenv("ETL_TEST_ISOLATED","1")
    base=load_settings();settings=replace(base,db=replace(base.db,port=13319))
    class Socket:
        def getpeername(self):return ('127.0.0.1',3306)
    class Connection:
        _sock=Socket()
    @contextmanager
    def wrong_connection(settings):yield Connection()
    monkeypatch.setattr(runtime,"source_connection",wrong_connection)
    with pytest.raises(ConfigError,match="Actual socket port differs"):
        runtime.verify_runtime(settings)


def test_secret_redaction_and_no_committed_claim():
    assert "secret" not in runtime.safe_message("Settings(password='secret')")


@pytest.mark.integration
def test_runtime_verifies_real_source_target_and_server_uuid(settings):
    observation=runtime.verify_runtime(settings)
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT @@server_uuid AS server_uuid")
            actual=cursor.fetchone()["server_uuid"]
    assert observation["endpoint"]==f"{settings.db.host}:{settings.db.port}"
    assert all(row["peer_port"]==settings.db.port and row["server_uuid"]==actual for row in observation["connections"])
    assert {r["schema"] for r in observation["connections"]}=={settings.db.source_db,settings.db.target_db}


@pytest.mark.integration
def test_unreachable_configured_port_has_no_default_fallback(settings,monkeypatch):
    from pymysql.connections import Connection
    original=Connection.connect;ports=[]
    def observe(self,*args,**kwargs):
        ports.append(self.port);return original(self,*args,**kwargs)
    monkeypatch.setattr(Connection,"connect",observe)
    with pytest.raises(ConfigError,match="no fallback attempted"):
        runtime.verify_runtime(replace(settings,db=replace(settings.db,port=1)))
    assert ports==[1]
