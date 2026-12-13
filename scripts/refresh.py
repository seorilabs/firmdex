"""Attach a verified Actions run to the approved release's review record."""
import json,os
from pathlib import Path
run=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['workflow_run']
evidence=json.loads(Path('development-evidence.web.before-deploy.json').read_text())
assert run['conclusion']=='success' and run['head_sha']==evidence['sourceSha']
assert run['event'] in ('workflow_dispatch','schedule') and run['head_branch']=='main'
assert run['head_repository']['full_name']=='seorilabs/firmdex'
evidence['runs']=[dict(id='web',kind='web-browser',executor='ci',sourceSha=run['head_sha'],
    plannedAt=run['created_at'],startedAt=run['run_started_at'],completedAt=run['updated_at'],
    ciRun=dict(url=run['html_url']),isolatedData='Isolated Chromium contexts on locally served Pages artifact',
    scenarios=[dict(id='full',status='passed',featureIds=['atlas','search','compare','collection','source','regions','rankings','disclosures','ads'],evidence=[run['html_url']])])]
Path('current.json').write_text(json.dumps(evidence))
