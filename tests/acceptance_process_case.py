"""Synthetic external services for process-level acceptance regression only.

The real main/orchestration/validators/reporting run unchanged. MySQL, ETL and
pytest subprocesses are replaced with deterministic test fixtures, so these
cases are portable pure tests. Real services are covered separately by E2E QA.
"""
from contextlib import contextmanager
from copy import deepcopy
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from uuid import UUID

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import yaml
from scripts import acceptance as app
from scripts.acceptance_evidence import DIMENSIONS,REJECT_FIELDS
from etl.config import load_settings
from etl.errors import ConfigError
from etl.extract import PAYMENT_SOURCE_COLUMNS


def execute(case, folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    output=folder/'evidence';output.mkdir()
    app.EVIDENCE_DIR=output;app.RUNS_DIR=output/'runs'
    app.REPORT_PATH=output/'acceptance-report.md';app.TABLES_PATH=output/'report-tables.md'
    config=yaml.safe_load((ROOT/'config/etl.yaml').read_text(encoding='utf-8'))
    config['rules']['max_amount']=900000000
    config['paths']['student_csv']=str(folder/'selected-source.csv')
    path=folder/'selected.yaml';path.write_text(yaml.safe_dump(config),encoding='utf-8')
    ids=[str(UUID(int=i)) for i in (1,2)];rows_by_id={};calls=[];run_number=0
    def pipeline(args,artifacts,temp_config,settings):
        nonlocal run_number
        bid=ids[run_number];run_number+=1
        directory=artifacts/f'run_{bid}';(directory/'landing').mkdir(parents=True)
        students=b'ma_sv,ho_ten,ngay_sinh,email,lop,khoa,updated_at\nSV005,Student,2000-01-01,,C,K,2025-01-01\n'
        (directory/'landing/students.csv').write_bytes(students)
        (directory/'landing/payments.jsonl').write_text(json.dumps({k:'value' for k in PAYMENT_SOURCE_COLUMNS})+'\n',encoding='utf-8')
        (directory/'etl.log').write_text(f'INFO | {bid} | batch={bid}',encoding='utf-8')
        rows=[{'source':source,'row_no':None,'rule_code':'STALE_RECORD','reason':'synthetic stale','disposition':'SKIPPED','raw_record':json.dumps({'key':source})} for source in ('CSV','MYSQL')]
        rows_by_id[bid]=rows
        with (directory/'rejects.csv').open('w',encoding='utf-8',newline='') as handle:
            writer=csv.DictWriter(handle,fieldnames=REJECT_FIELDS);writer.writeheader()
            writer.writerows({**{k:r[k] for k in REJECT_FIELDS if k!='raw'},'raw':r['raw_record']} for r in rows)
        stages={s:{'input':1,'valid':1,'rejected':0} for s in ('students','payments')}
        counts={**deepcopy(stages),'load':{s:{'inserted':0,'updated':0,'skipped':1} for s in stages}}
        dq={**deepcopy(stages),'reject_by_code':{'STALE_RECORD':2},'dimensions':{k:1.0 for k in DIMENSIONS},'dimension_details':{k:{'numerator':0,'denominator':1} for k in DIMENSIONS}}
        for name,data in [('counts.json',counts),('dq_report.json',dq)]: (directory/name).write_text(json.dumps(data),encoding='utf-8')
        batch={'batch_id':bid,'run_mode':'FULL','status':'SUCCESS','source_file_hash':hashlib.sha256(students).hexdigest(),'extracted':2,'valid':2,'rejected':2,'inserted':0,'updated':0,'skipped':2}
        # Keep DB, CSV, DQ and batch.rejected mutually consistent while varying
        # their independent relationship to the load counters.
        if case == 'zero-stale' or (run_number == 2 and case in ('stale-missing-one','stale-missing-all','stale-extra','stale-wrong-source')):
            if case == 'zero-stale':
                rows=[]
                for stage in counts['load'].values():
                    stage.update(inserted=0,updated=1,skipped=0)
                batch.update(inserted=0,updated=2,skipped=0)
            elif case == 'stale-missing-one': rows=rows[:1]
            elif case == 'stale-missing-all': rows=[]
            elif case == 'stale-extra': rows=rows+[deepcopy(rows[0])]
            elif case == 'stale-wrong-source': rows=[{**r,'source':'CSV'} for r in rows]
            rows_by_id[bid]=rows
            batch['rejected']=len(rows)
            dq['reject_by_code']={'STALE_RECORD':len(rows)} if rows else {}
            with (directory/'rejects.csv').open('w',encoding='utf-8',newline='') as handle:
                writer=csv.DictWriter(handle,fieldnames=REJECT_FIELDS);writer.writeheader()
                writer.writerows({**{k:r[k] for k in REJECT_FIELDS if k!='raw'},'raw':r['raw_record']} for r in rows)
            for name,data in [('counts.json',counts),('dq_report.json',dq)]: (directory/name).write_text(json.dumps(data),encoding='utf-8')
        if run_number == 2 and case.startswith('invalid-skipped-'):
            counts['load']['students']['skipped']={'bool':True,'negative':-1,'float':1.0,'string':'1'}[case.removeprefix('invalid-skipped-')]
            (directory/'counts.json').write_text(json.dumps(counts),encoding='utf-8')
        if run_number==2:
            if case=='counts':
                wrong=deepcopy(counts);wrong['load']['students']['skipped']=0
                (directory/'counts.json').write_text(json.dumps(wrong),encoding='utf-8')
            elif case=='csv':
                with (directory/'rejects.csv').open(encoding='utf-8',newline='') as f: all_rows=list(csv.reader(f))
                with (directory/'rejects.csv').open('w',encoding='utf-8',newline='') as f:csv.writer(f).writerows(all_rows[:-1])
            elif case=='stale':
                dq['reject_by_code']['STALE_RECORD']=1;(directory/'dq_report.json').write_text(json.dumps(dq),encoding='utf-8')
            elif case=='missing': (directory/'counts.json').unlink()
            elif case=='malformed': (directory/'counts.json').write_text('{',encoding='utf-8')
            elif case=='batch': batch['batch_id']=str(UUID(int=3))
        return subprocess.CompletedProcess([],0,'',''),directory,counts,batch
    class Cursor:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def execute(self,sql,args):
            assert 'FROM etl_reject' in sql;self.bid=args[0]
        def fetchall(self):return rows_by_id.get(self.bid,[])
    class Connection:
        def cursor(self):return Cursor()
    @contextmanager
    def connection(settings):yield Connection()
    def verify(settings):
        if case=='endpoint':raise ConfigError('Controlled actual endpoint mismatch; no fallback attempted')
        return {'endpoint':f'{settings.db.host}:{settings.db.port}','connections':[]}
    def external(command,**kwargs):
        child_env=kwargs['env'];assert child_env is not None
        with patch.dict(os.environ,child_env,clear=True):
            from tests.conftest import settings as root_settings
            from tests.test_transform import settings as transform_settings
            from tests.qa.conftest import base_settings
            base_settings.cache_clear()
            resolved=[root_settings.__wrapped__(),transform_settings.__wrapped__(),base_settings(),load_settings()]
            assert all(s.rules.max_amount==900000000 and s.paths.student_csv==folder/'selected-source.csv' and s.db.port==int(child_env['MYSQL_PORT']) for s in resolved)
        calls.append({'command':command,'config':child_env['ETL_CONFIG'],'port':child_env['MYSQL_PORT'],'fixtures_verified':True})
        if 'dq-trend' in command: text='| batch | score |\n|---|---|\n'+''.join(f'| {bid} | 1 |\n' for bid in ids)
        elif 'trace' in command:text='SV005 GD000005'
        else:text='1 passed'
        return subprocess.CompletedProcess(command,0,text,'')
    os.environ['ETL_TEST_ISOLATED']='1' # Synthetic services only; no real connection.
    with patch.object(app,'_pipeline',pipeline),patch.object(app,'target_connection',connection),patch.object(app,'verify_runtime',verify),patch.object(app,'_counts',lambda s:{'dim_sinh_vien':1,'fact_thanh_toan':1,'stg_sinh_vien':1,'stg_thanh_toan':1,'etl_reject':0}),patch.object(app,'_chaos_case',lambda code,*args:app.Result(code,'synthetic chaos','PASS','fixture','fixture')),patch('subprocess.run',external):
        code=app.main(['--config',str(path)])
    report=app.REPORT_PATH.read_text(encoding='utf-8')
    statuses={parts[1].strip():parts[3].strip() for line in report.splitlines() if line.startswith('| T') for parts in [line.split('|')]}
    (folder/'result.json').write_text(json.dumps({'exit':code,'statuses':statuses,'calls':calls}),encoding='utf-8')
    return code

if __name__=='__main__':raise SystemExit(execute(sys.argv[1],sys.argv[2]))
