"""Drop start-failed rows, and skipped rows of the series they cut short (retry pass). usage: in.jsonl out.jsonl"""
import json,sys
R=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]
key=lambda r:(r['engine'],r['mode'],str(r.get('knob') or ''),r['rows'],r['pattern'],r.get('tag') or '')
bad={key(r) for r in R if r['outcome']=='start-failed'}
keep=[r for r in R if not(r['outcome']=='start-failed' or (r['outcome']=='skipped' and key(r) in bad))]
open(sys.argv[2],'w').write(''.join(json.dumps(r)+'\n' for r in keep))
print(len(R),'->',len(keep)); [print('retry',r['id'],r['outcome']) for r in R if r not in keep]
