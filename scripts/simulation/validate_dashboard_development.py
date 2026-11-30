import json,time,uuid,urllib.request
from pathlib import Path
root=Path.cwd();token=(root/'.build-tmp/platform-secrets/access_token').read_text()
def call(path,body=None):
 req=urllib.request.Request('http://127.0.0.1:8510'+path,data=None if body is None else json.dumps(body).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','Idempotency-Key':uuid.uuid4().hex})
 with urllib.request.urlopen(req,timeout=30) as f:return json.load(f)
results=[]
payloads={}
for scenario in call('/scenarios')['development_scenarios']:
 run=call('/runs',{'fixture':'rule_based_development_v1','development':{'scenario':scenario,'reference_contract_confirmed':True}})
 deadline=time.monotonic()+120
 while run['state'] in ('queued','running') and time.monotonic()<deadline:
  time.sleep(1);run=call('/runs/'+run['id'])
 assert run['state']=='completed',(scenario,run)
 data=run['result'];assert len(data['observations'])==73
 assert len(data['forecasts'])==71
 for issue in data['forecasts']:
  for row in issue['rows']:
   assert row['source_step'] < issue['issue_step'] < row['target_step']
 assert data['metrics']['transitions']==72
 assert all(data['metrics'][key]>=0 for key in ['import_kwh','export_kwh','ev_charge_kwh'])
 payloads[scenario]=data
 assert all(set(row)=={'step','readings'} for row in data['observations'])
 results.append({'scenario':scenario,'status':run['state'],'observations':len(data['observations']),'method':data['method']})
 print(results[-1],flush=True)
(root/'reports/setup/dashboard_development_validation.json').write_text(json.dumps(results,indent=2))

for scenario in ['pv_overforecast','temperature_warm_bias','fixed_load_underforecast']:
 assert payloads[scenario]['observations']==payloads['healthy_summer']['observations']
 assert payloads[scenario]['forecasts']!=payloads['healthy_summer']['forecasts']
 assert payloads[scenario]['forecasts'][:33]==payloads['healthy_summer']['forecasts'][:33]
for scenario,onset,control in [('heating_capacity',16,'healthy_winter'),('cooling_capacity',16,'healthy_summer'),('ev_power',17,'healthy_winter'),('pv_output',16,'healthy_summer'),('battery_discharge',24,'healthy_winter'),('battery_capacity',2,'healthy_winter'),('battery_efficiency',2,'healthy_winter')]:
 assert payloads[scenario]['observations'][:onset+1]==payloads[control]['observations'][:onset+1]
for scenario in ['occupied_temperature_update','earlier_ev_deadline']:
 assert payloads[scenario]['preference_update'] is not None
assert len(call('/development/results')['rows'])>=len(results)
print('PASS forecast timing, unchanged forecast-case plants, pre-onset equality, preferences and results endpoint')
