"""Reset refusal, stopped-server bootstrap and fresh metadata at process boundary."""
import json
import os
import subprocess
import sys

import pytest
from etl.config import PROJECT_ROOT


@pytest.mark.parametrize('case', ['no-reset','initial-stopped','changed-uuid','same-uuid','down-failure','bootstrap-failure','timeout','wrong-endpoint','wrong-schema','ownership','foreign-consumer','config-conflict','bind-change','volume-label','network-label','config-hash','config-path','volume-consumer','extra-volume','missing-manifest'])
def test_reset_process_contract(tmp_path,case):
    env={**os.environ,'MYSQL_HOST':'127.0.0.1','MYSQL_PORT':'13319','MYSQL_USER':'etl','MYSQL_PASSWORD':'synthetic-secret','SOURCE_DB':'payment_db','TARGET_DB':'edu_dw','ETL_TEST_ISOLATED':'1'}
    folder=tmp_path/'case'
    process=subprocess.run([sys.executable,'-B',str(PROJECT_ROOT/'tests/reset_process_case.py'),case,str(folder)],cwd=PROJECT_ROOT,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60)
    assert (folder/'result.json').exists(),process.stdout+process.stderr
    result=json.loads((folder/'result.json').read_text(encoding='utf-8'))
    positive=case in ('no-reset','initial-stopped','changed-uuid','same-uuid')
    assert process.returncode==result['exit']==(0 if positive else 1),process.stdout+process.stderr
    destructive=[c for c in result['calls'] if 'down' in c or 'up' in c]
    refusal=case in ('ownership','foreign-consumer','config-conflict','bind-change','volume-label','network-label','config-hash','config-path','volume-consumer','extra-volume','missing-manifest')
    if refusal or case=='no-reset':
        assert not destructive
    if positive:
        assert len(result['execution'])==1
        uuids={r['server_uuid'] for r in result['execution'][0]['connections']}
        assert uuids=={result['actual_uuid']}
        assert result['verifications']==[result['actual_uuid']]
        assert ('after-reset' if case in ('initial-stopped','changed-uuid') else 'before-reset') in result['report']
    else:
        assert result['execution']==[] and '| T16 |' in result['report'] and '| FAIL |' in result['report']
        if case in ('down-failure','bootstrap-failure') or refusal:
            assert result['verifications']==[]
    if case=='down-failure':assert len(destructive)==1
    assert 'synthetic-secret' not in result['report'] and 'synthetic-root' not in result['report']
