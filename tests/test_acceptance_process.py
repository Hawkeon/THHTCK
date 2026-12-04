"""Every negative case must make the actual acceptance process fail its gate."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
from etl.config import PROJECT_ROOT


@pytest.mark.parametrize('case,gate',[
    ('control',None),('counts','T13'),('csv','T13'),('stale','T14'),
    ('missing','T15'),('malformed','T15'),('batch','T15'),('endpoint','T16'),
])
def test_acceptance_process_exits_for_the_injected_reason(tmp_path,case,gate):
    environment={**os.environ,'MYSQL_PORT':'13319','ETL_CONFIG':str(tmp_path/'ignored-environment.yaml')}
    process=subprocess.run([sys.executable,'-B',str(PROJECT_ROOT/'tests/acceptance_process_case.py'),case,str(tmp_path/'case')],cwd=PROJECT_ROOT,env=environment,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60)
    path=tmp_path/'case/result.json'
    assert path.exists(),process.stdout+process.stderr
    result=json.loads(path.read_text(encoding='utf-8'))
    assert result['exit']==process.returncode
    if gate is None:
        assert process.returncode==0
        assert len(result['statuses'])==16 and set(result['statuses'].values())=={'PASS'}
    else:
        assert process.returncode==1
        assert result['statuses'][gate]=='FAIL'
        if gate!='T16':
            assert all(result['statuses'][f'T{i:02}']=='PASS' for i in range(1,13))
            assert result['statuses']['T16']=='PASS'
    if gate!='T16':
        assert result['calls'] and all(c['port']=='13319' and c['fixtures_verified'] for c in result['calls'])
        report=(tmp_path/'case/evidence/acceptance-report.md').read_text(encoding='utf-8')
        assert '127.0.0.1:13319' in report
        assert 'persistent, committed' not in report
