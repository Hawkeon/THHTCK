"""Controlled Docker/SQL services; real reset guard, CLI, reports and exit path."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from etl.errors import ConfigError
from scripts import acceptance as app
from scripts import acceptance_reset as reset
from scripts.acceptance_runtime import runtime_environment
from etl.config import load_settings


def execute(case,folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    (folder/'tmp').mkdir();tempfile.tempdir=str(folder/'tmp')
    app.EVIDENCE_DIR=folder/'evidence';app.RUNS_DIR=app.EVIDENCE_DIR/'runs'
    app.REPORT_PATH=app.EVIDENCE_DIR/'acceptance-report.md';app.TABLES_PATH=app.EVIDENCE_DIR/'report-tables.md'
    compose=folder/'compose.json';compose.write_text('{}')
    bind=folder/'init.sql';bind.write_text('SELECT 1;')
    project='thhtckqa_synthetic';session='synthetic_reset_session'
    labels={'qa.owner':'THHTCK','qa.session':session,'qa.purpose':'acceptance-reset'}
    live_labels={**labels,'com.docker.compose.project':project,'com.docker.compose.service':'mysql','com.docker.compose.project.working_dir':str(folder),'com.docker.compose.project.config_files':str(compose)}
    config={'name':project,'services':{'mysql':{'image':'mysql:8.0','labels':labels,'environment':{'MYSQL_DATABASE':'payment_db','MYSQL_USER':'etl','MYSQL_PASSWORD':'synthetic-secret','MYSQL_ROOT_PASSWORD':'synthetic-root'},'ports':[{'host_ip':'127.0.0.1','published':'13319','target':3306}],'networks':{'qa':None},'volumes':[{'type':'volume','source':'data','target':'/var/lib/mysql'},{'type':'bind','source':str(bind),'target':'/init.sql','read_only':True}]}},'volumes':{'data':{'name':'qa_data','labels':labels}},'networks':{'qa':{'name':'qa_network','labels':labels}}}
    container={'Id':'container-id','Config':{'Labels':live_labels},'HostConfig':{'PortBindings':{'3306/tcp':[{'HostIp':'127.0.0.1','HostPort':'13319'}]}},'Mounts':[{'Type':'volume','Name':'qa_data','Destination':'/var/lib/mysql','RW':True},{'Type':'bind','RW':False}],'NetworkSettings':{'Networks':{'qa_network':{}}}}
    volume={'Name':'qa_data','CreatedAt':'synthetic-date','Labels':{**labels,'com.docker.compose.project':project},'Options':None}
    network={'Id':'network-id','Labels':{**labels,'com.docker.compose.project':project},'Containers':{'container-id':{}}}
    manifest={'project':project,'session':session,'compose_file':str(compose),'project_directory':str(folder),'config_sha256':reset.config_digest(config),'bind_sha256':{str(bind):reset.bind_digest(bind)},'container_id':'container-id','volume_name':'qa_data','volume_created_at':'synthetic-date','network_id':'network-id'}
    path=folder/'manifest.json';path.write_text(json.dumps(manifest))
    calls=[];uuid='before-reset';verifications=[];execution=[]
    if case=='ownership': container['Config']['Labels']={**live_labels,'qa.session':'someone-else'}
    if case=='foreign-consumer': network['Containers']['foreign-container']={}
    if case=='volume-label': volume['Labels']={**volume['Labels'],'qa.owner':'other-project'}
    if case=='network-label': network['Labels']={**network['Labels'],'qa.owner':'other-project'}
    if case=='config-hash': manifest['config_sha256']='invalid';path.write_text(json.dumps(manifest))
    if case=='config-path': container['Config']['Labels']={**live_labels,'com.docker.compose.project.config_files':str(folder/'foreign.json')}
    if case=='config-conflict': os.environ['MYSQL_PORT']='13320'
    if case=='bind-change':bind.write_text('changed')
    def docker(command,**kwargs):
        nonlocal uuid
        assert command[0]=='docker'
        args=command[1:];calls.append(args)
        code=0;value=None
        if args[0]=='compose':
            if 'config' in args:value=config
            elif 'down' in args:
                if case=='down-failure':code=23
            elif 'up' in args:
                if case=='bootstrap-failure':code=24
                if case!='same-uuid':uuid='after-reset'
            else:raise AssertionError(args)
        elif args[0]=='inspect':value=[container]
        elif args[:2]==['volume','inspect']:value=[volume]
        elif args[:2]==['network','inspect']:value=[network]
        elif args[0]=='ps':return subprocess.CompletedProcess(command,0,'container-id\nforeign-id\n' if case=='volume-consumer' and any(a.startswith('volume=') for a in args) else 'container-id\n','')
        elif args[:2]==['volume','ls']:return subprocess.CompletedProcess(command,0,'qa_data\nforeign_volume\n' if case=='extra-volume' else 'qa_data\n','')
        elif args[:2]==['network','ls']:return subprocess.CompletedProcess(command,0,'network-id\n','')
        else:raise AssertionError(args)
        return subprocess.CompletedProcess(command,code,json.dumps(value) if value is not None else '', 'synthetic service failure' if code else '')
    def verify(settings):
        verifications.append(uuid)
        if case=='initial-stopped' and uuid=='before-reset':raise ConfigError('Initial DB unavailable')
        if case in ('timeout','wrong-endpoint','wrong-schema'):raise ConfigError('Controlled post-reset verification failure; no fallback attempted')
        return {'endpoint':f'{settings.db.host}:{settings.db.port}','connections':[{'server_uuid':uuid,'schema':schema,'peer_port':settings.db.port} for schema in ('payment_db','edu_dw')]}
    def run_suite(settings,artifacts,config,runtime):
        execution.append(runtime)
        row=app.Result('T16','runtime','PASS',json.dumps(runtime),'verify')
        pre={t:0 for t in ('dim_sinh_vien','fact_thanh_toan','stg_sinh_vien','stg_thanh_toan','etl_reject')};pre['_host']=runtime['endpoint']
        app._write_reports(results=[row],pre=pre,run1=None,run2=None,run1_dir=None,dq1=None,exit_code=0,recon1=None,recon2=None)
        return 0
    real_reset=reset.reset_and_verify
    def bounded(settings,manifest):return real_reset(settings,manifest,timeout=0,interval=0)
    args=['--config',str(ROOT/'config/etl.yaml')]
    if case=='missing-manifest':args+=['--reset']
    elif case!='no-reset':args+=['--reset','--reset-manifest',str(path)]
    with patch.object(app,'verify_runtime',verify),patch.object(reset,'verify_runtime',verify),patch.object(app,'reset_and_verify',bounded),patch.object(app,'_execute_acceptance',run_suite),patch.object(subprocess,'run',docker):
        code=app.main(args)
    report=app.REPORT_PATH.read_text(encoding='utf-8')
    result={'exit':code,'calls':calls,'verifications':verifications,'execution':execution,'actual_uuid':uuid,'report':report}
    (folder/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return code

if __name__=='__main__':raise SystemExit(execute(sys.argv[1],sys.argv[2]))
