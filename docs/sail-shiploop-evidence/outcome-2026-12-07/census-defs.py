import json,re,glob,sys
for p in open('prods.txt').read().split():
    r=glob.glob(p+'/.shiploop-runs/*/run/state.md')[0]
    t=open(r).read()
    print('#####',p.split('e2e-runs/')[1],'(state.md)')
    seen=set(); dec=json.JSONDecoder()
    for m in re.finditer(r'"defaults"\s*:\s*',t):
        try: v,_=dec.raw_decode(t[m.end():])
        except Exception as e: print('parse fail',e); continue
        key=json.dumps(v,sort_keys=True)
        if key in seen: continue
        seen.add(key)
        print(' defaults array, %d items'%len(v))
        for i in v:
            if isinstance(i,dict):
                print('  - Q:',i.get('question','')[:160]); print('    default:',str(i.get('default'))[:330]); 
                if i.get('alternative'): print('    alt:',str(i['alternative'])[:200])
            else: print('  -',str(i)[:300])
