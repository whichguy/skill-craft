import json,sys,os,collections,glob
def jl(p):
    kinds=collections.Counter(); keys=collections.Counter(); n=0; bad=0; maxlen=0
    for line in open(p,errors='replace'):
        line=line.strip()
        if not line: continue
        n+=1; maxlen=max(maxlen,len(line))
        try: o=json.loads(line)
        except Exception: bad+=1; continue
        if isinstance(o,dict):
            k=o.get('event') or o.get('kind') or o.get('type') or o.get('ev') or '?'
            if isinstance(k,dict): k=str(list(k)[:2])
            kinds[str(k)]+=1
            for kk in o: keys[kk]+=1
    return n,bad,maxlen,kinds,keys
for p in sys.argv[1:]:
    n,bad,ml,k,ks=jl(p)
    print('==',p,os.path.getsize(p),'bytes lines',n,'bad',bad,'maxline',ml)
    print('  kinds',dict(k.most_common(40)))
    print('  keys',dict(ks.most_common(40)))
