"""Verify effective deployment controls from docker compose config --format json."""
import json
import sys

config=json.load(sys.stdin)
service=config['services']['marketshield']
assert len(service['ports'])==1
port=service['ports'][0]
assert port['host_ip']=='127.0.0.1' and port['target']==8000
assert service['read_only'] and 'ALL' in service['cap_drop']
assert 'no-new-privileges:true' in service['security_opt']
assert not service.get('privileged') and not service.get('network_mode')
assert len(service['volumes'])==1
volume=service['volumes'][0]
assert volume['type']=='volume' and volume['target']=='/app/private'
print('Compose policy checks passed')
