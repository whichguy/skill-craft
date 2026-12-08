import json,sys,collections
p=sys.argv[1]
L=collections.Counter(); ofp=collections.Counter(); trunc=0; nrun=0; fullpaths=set()
import re
for line in open(p):
    o=json.loads(line)
    if o.get('type')=='tool_call_update':
        ro=o.get('rawOutput')
        if isinstance(ro,dict) and ro.get('type')=='run_command':
            nrun+=1
            L[min(len(ro.get('command') or ''),9999)//100*100]+=1
            s=ro.get('output_for_prompt') or ''
            ofp[len(s)//2000*2000]+=1
            if 'truncated due to being too long' in s:
                trunc+=1
                m=re.search(r'file://(\S+)',s); 
                if m: fullpaths.add(m.group(1)[:200])
        elif isinstance(ro,dict): L[('other',ro.get('type'))]+=1
print('run_command outputs',nrun,'cmd len buckets',sorted([(k,v) for k,v in L.items() if not isinstance(k,tuple)]))
print('other',[(k,v) for k,v in L.items() if isinstance(k,tuple)])
print('output_for_prompt len buckets',sorted(ofp.items()))
print('truncated-to-file',trunc); 
for f in list(fullpaths)[:3]: print(' ',f)
