import sys, os, secrets, tempfile, time, subprocess, concurrent.futures
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stand import Stand,docker
passwords={x:secrets.token_hex(24) for x in ('alice','bob','operator')}; env=os.environ.copy()
hook=os.environ['CAMPUSDESK_CRASH_HOOK']
args=['create','--read-only','--tmpfs','/tmp','--cap-drop','ALL','--security-opt','no-new-privileges','-p','127.0.0.1::8080','-v','/data','-v',hook+':/probe/hook.so:ro','-e','LD_PRELOAD=/probe/hook.so']
for k,v in passwords.items(): env['CAMPUS_'+k.upper()+'_PASSWORD']=v;args+=['-e','CAMPUS_'+k.upper()+'_PASSWORD']
c=docker(*args,'campusdesk:ek3',env=env)
try:
 docker('start',c);api=Stand(c,passwords);api.ready();alice=api.login('alice');op=api.login('operator')
 ticket=api.expect(201,'POST','/tickets',alice,{'title':'Before crash','description':'Synthetic baseline'});path='/tickets/'+ticket['id'];before=api.expect(200,'GET',path,alice);audit=api.expect(200,'GET','/audit',op)
 with tempfile.TemporaryDirectory() as d:
  file=Path(d)/'store.json';docker('cp',c+':/data/store.json',str(file));original=file.read_bytes()
  docker('exec',c,'touch','/data/probe-arm')
  with concurrent.futures.ThreadPoolExecutor(1) as pool:
   req=pool.submit(api.call,'PATCH',path,alice,{'title':'Interrupted update','description':'Synthetic update','expectedVersion':before['version']})
   for _ in range(100):
    p=subprocess.run(['docker','exec',c,'test','-f','/data/probe-reached'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if p.returncode==0:break
    if req.done(): raise RuntimeError('Request finished before interception; no phase proof')
    time.sleep(.05)
   else:raise RuntimeError('Timed out waiting for rename interception')
   print('HOOK: intercepted rename before original call',flush=True)
   files=docker('exec',c,'sh','-c','ls /data/store.json.*.tmp');assert files, 'Temporary file absent at interception'; print('TEMP exists:',bool(files),flush=True)
   docker('cp',c+':/data/store.json',str(file));assert file.read_bytes()==original; print('ORIGINAL bytes unchanged before kill: True',flush=True)
   docker('kill',c)
   try:
    response=req.result(timeout=10)
   except (OSError, EOFError) as e:
    print('REQUEST:',type(e).__name__)
   else:
    raise AssertionError(f'Interrupted request unexpectedly returned {response!r}')
  docker('start',c);api.ready();docker('exec',c,'rm','-f','/data/probe-arm');alice=api.login('alice');op=api.login('operator')
  after=api.expect(200,'GET',path,alice);newaudit=api.expect(200,'GET','/audit',op);docker('cp',c+':/data/store.json',str(file))
  assert after==before and newaudit==audit and file.read_bytes()==original; print('RESTART: previous state, audit and file unchanged',flush=True)
  print('LEFTOVER temp files:',docker('exec',c,'sh','-c','ls /data/store.json.*.tmp 2>/dev/null | wc -l'),flush=True)
  updated=api.expect(200,'PATCH',path,alice,{'title':'After restart','description':'Recovery test','expectedVersion':after['version']});events=api.expect(200,'GET','/audit',op)
  assert updated['version']==before['version']+1 and len(events)==len(newaudit)+1; print('NEXT UPDATE: version:',updated['version'],'audit delta:',len(events)-len(newaudit),flush=True)
  docker('restart',c);api.ready();alice=api.login('alice');op=api.login('operator');assert api.expect(200,'GET',path,alice)==updated and api.expect(200,'GET','/audit',op)==events; print('SECOND RESTART: update and audit persisted',flush=True)
finally:
 docker('rm','-fv',c)
