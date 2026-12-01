"""Exercise an already-running local app without resetting data or exposing secrets."""
import argparse
import json
from pathlib import Path
import httpx

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--url',default='http://127.0.0.1:8001')
    args=parser.parse_args()
    with httpx.Client(base_url=args.url,timeout=90,trust_env=False) as client:
        health=client.get('/health');health.raise_for_status()
        assert health.json()['database']=='postgresql'
        token=client.get('/api/session').json()['data']['csrf']
        client.headers['X-CSRF-Token']=token
        generated=client.post('/api/rosters/generate',json={'year':2026,'month':12,'name':'Container verification December'})
        generated.raise_for_status()
        roster=generated.json()['data'];assert roster['valid']
        checks={}
        for scope in ['company','pod','brand','process','employee']:
            result=client.get(f"/api/rosters/{roster['id']}",params={'scope':scope,**({'scope_id':1} if scope!='company' else {})})
            result.raise_for_status();data=result.json()['data']
            assert data['rows'] and data['coverage']
            checks[scope]={'employee_rows':len(data['rows']),'coverage_units':len(data['coverage'])}
        for path in ['/','/employees','/roster','/conflicts','/copilot','/docs','/static/vendor/bootstrap.min.css','/static/vendor/chart.umd.js']:
            assert client.get(path).status_code==200,path
        assert client.post(f"/api/rosters/{roster['id']}/validate").json()['valid']
        assert client.get(f"/api/rosters/{roster['id']}/export?format=xlsx").status_code==200
        report={'health':health.json(),'roster_id':roster['id'],'valid':roster['valid'],'solver_status':roster['solver_status'],'runtime_seconds':roster['runtime_seconds'],'views':checks}
        target=Path('output/qa');target.mkdir(parents=True,exist_ok=True)
        (target/'container-smoke.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps(report))
