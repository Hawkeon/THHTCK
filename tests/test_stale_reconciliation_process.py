"""Independent load counters must detect mutually consistent missing audit."""
import json
import os
import subprocess
import sys

import pytest
from etl.config import PROJECT_ROOT


@pytest.mark.parametrize('case', ['control','zero-stale','stale-missing-one','stale-missing-all','stale-extra','stale-wrong-source','invalid-skipped-bool','invalid-skipped-negative','invalid-skipped-float','invalid-skipped-string'])
def test_stale_counter_gate_in_real_acceptance_process(tmp_path, case):
    folder=tmp_path/'case'
    env={**os.environ,'MYSQL_PORT':'13319','ETL_CONFIG':str(tmp_path/'ignored.yaml')}
    process=subprocess.run([sys.executable,'-B',str(PROJECT_ROOT/'tests/acceptance_process_case.py'),case,str(folder)],cwd=PROJECT_ROOT,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60)
    result=json.loads((folder/'result.json').read_text(encoding='utf-8'))
    positive=case in ('control','zero-stale')
    assert result['exit']==process.returncode==(0 if positive else 1),process.stdout+process.stderr
    if positive:
        assert len(result['statuses'])==16 and set(result['statuses'].values())=={'PASS'}
    else:
        assert result['statuses']['T14']=='FAIL'
        assert all(result['statuses'][f'T{i:02}']=='PASS' for i in range(1,13))
        assert result['statuses']['T16']=='PASS'
        report=(folder/'evidence/acceptance-report.md').read_text(encoding='utf-8')
        if case.startswith('stale-'):
            assert result['statuses']['T13']==result['statuses']['T15']=='PASS'
            assert 'run 1: PASS' in report
            assert 'expected=' in report and 'actual=' in report and 'delta=' in report
            assert '00000000-0000-0000-0000-000000000002' in report
