import json,time,uuid,urllib.request,urllib.error
from pathlib import Path
base='http://127.0.0.1:8510'
token=Path('.build-tmp/platform-secrets/access_token').read_text()
def req(path,body=None):
 r=urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','Idempotency-Key':uuid.uuid4().hex})
 with urllib.request.urlopen(r,timeout=30) as f:return json.load(f)
conditions=['none','timeout','malformed','disagree','revoked','missing','no_delivery','lost_acknowledgement','stale_evidence','invalid_schedule','diagnostic_abstention']
jobs=[]
for topology in ['centralized','hierarchical','decentralized']:
 for condition in conditions:
  m={'topology':topology,'condition':condition}
  jobs.append((m,req('/runs',m)['id']))
for condition in conditions:
 if condition!='disagree':
  m={'variant':'single_action','condition':condition}
  jobs.append((m,req('/runs',m)['id']))
results=[]
for manifest,rid in jobs:
 deadline=time.monotonic()+300
 while time.monotonic()<deadline:
  run=req('/runs/'+rid)
  if run['state'] in ['completed','failed','cancelled']:break
  time.sleep(1)
 assert run['state']=='completed',(manifest,run)
 assert req('/runs/'+rid+'/manifest')==run['manifest']
 result=run['result'];results.append({'manifest':manifest,'state':run['state'],'outcome':result.get('status'),'verified':result.get('verified_ev_fixture'),'reason':result.get('reason')})
 print(json.dumps(results[-1]),flush=True)
for invalid in [{'variant':'single_action','condition':'disagree'},{'provider':'gapgpt','condition':'timeout'},{'preference':{'ev_gain_kwh':.3,'confirmed':True}}]:
 try:req('/runs/validate',invalid);raise AssertionError('invalid accepted')
 except urllib.error.HTTPError as e:assert e.code==422
for text in ['add 0.6 kWh','more charge']:
 assert req('/preferences/preview',{'text':text})['status'] in ['draft','clarification_required']
assert req('/causal-graph')['nodes']
assert 'cohorts' in req('/comparisons')
Path('outputs/dashboard-redesign/scenario-results.json').write_text(json.dumps(results,indent=2))
print('PASS 43 scenario/topology/ablation executions, manifest exports, incompatibility rejection, preference interpretation, graph and comparison routes',flush=True)
