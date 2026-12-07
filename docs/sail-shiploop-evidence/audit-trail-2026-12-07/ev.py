import json,sys,collections
p=sys.argv[1]
lens=collections.Counter(); outl=[]; tools=collections.Counter(); ex=None; titles=[]
for i,line in enumerate(open(p)):
    o=json.loads(line)
    if o.get('type')=='tool_call':
        tools[o.get('toolName')]+=1
        ri=o.get('rawInput')
        s=json.dumps(ri) if not isinstance(ri,str) else ri
        cmd=None
        if isinstance(ri,dict):
            cmd=ri.get('CommandLine') or ri.get('command') or ri.get('Command')
        if cmd: lens[len(cmd)]+=1
        if ex is None and cmd and len(cmd)>500: ex=(i,o.get('toolName'),cmd[-80:],len(cmd), list(ri.keys()))
        titles.append(len(o.get('title') or ''))
    if o.get('type')=='tool_call_update':
        ro=o.get('rawOutput'); s=ro if isinstance(ro,str) else json.dumps(ro)
        outl.append(len(s or ''))
    if o.get('type')=='usage' and i<40: print('usage sample',json.dumps(o)[:400])
print('tools',tools)
print('cmd len top', sorted(lens.items())[-8:], 'n',sum(lens.values()))
print('ex',ex)
print('title max',max(titles) if titles else None)
outl.sort(); print('rawOutput len max',outl[-5:], 'n',len(outl))
