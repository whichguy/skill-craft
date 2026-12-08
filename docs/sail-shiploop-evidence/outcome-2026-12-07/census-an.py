import re,sys,subprocess,os
prods=[l.strip() for l in open('prods.txt')]
loc={ # file, start, end (1-based, inclusive)
}
def pagefile(w):
    fs=subprocess.check_output(['git','-C',w,'ls-files'],text=True).split('\n')
    for f in fs:
        if not f.endswith(('.js','.html','.mjs')) or f.startswith(('test/','scripts/','e2e/')):continue
        t=open(os.path.join(w,f),errors='replace').read()
        if re.search(r'<!doctype',t,re.I): return f,t
for p in prods:
    w=p+'/work'; name=p.split('/live/')[1]+('(A)' if 'first2' in p else '(B)')
    f,t=pagefile(w); L=t.split('\n')
    s=next(i for i,l in enumerate(L) if re.search('<!doctype',l,re.I)); e=next(i for i in range(len(L)-1,-1,-1) if '</html>' in L[i])
    page='\n'.join(L[s:e+1]); 
    css=''.join(re.findall(r'<style[^>]*>(.*?)</style>',page,re.S|re.I))
    js=''.join(re.findall(r'<script[^>]*>(.*?)</script>',page,re.S|re.I))
    body=re.sub(r'<style.*?</style>|<script.*?</script>','',page,flags=re.S|re.I)
    cnt=lambda pat,txt,fl=re.I:len(re.findall(pat,txt,fl))
    print('=====',name,f,'lines',s+1,'-',e+1,'bytes',len(page.encode()))
    print(' css bytes/lines',len(css.encode()),css.count('\n'),' js bytes/lines',len(js.encode()),js.count('\n'),' html-only lines',body.count('\n'))
    print(' external css/js files: link',cnt(r'<link[^>]+stylesheet',page),'script src',cnt(r'<script[^>]+src',page))
    print(' doctype',re.search(r'<!doctype[^>]*>',page,re.I).group(0),'| lang',re.findall(r'<html[^>]*>',page,re.I),'| viewport',re.findall(r'<meta[^>]*viewport[^>]*>',page,re.I))
    print(' title',re.findall(r'<title>(.*?)</title>',page,re.S|re.I))
    for tg in ['header','main','nav','footer','section','h1','h2','h3','aside','article','form','label','table','button','input','select','svg','canvas','a']:
        c=cnt(r'<%s[\s>]'%tg,body)
        # also count creations in JS
        cj=cnt(r"createElement\(['\"]%s['\"]\)|<%s[\s>]"%(tg,tg),js)
        if c or cj: print('   <%s> html:%d js-created/template:%d'%(tg,c,cj))
    print(' onclick attrs',re.findall(r'<(\w+)[^>]*\bonclick',page,re.I))
    print(' click listeners',re.findall(r'.{0,50}addEventListener\([\'"]click[\'"].{0,0}',js)[:8], '| .onclick=',cnt(r'\.onclick\s*=',js))
    print(' aria',sorted(set(re.findall(r'aria-[a-z]+',page))), 'count',cnt(r'aria-[a-z]+',page), '| setAttribute aria',cnt(r"setAttribute\(['\"]aria",js))
    print(' role=',cnt(r'role\s*=',page),sorted(set(re.findall(r'role\s*=\s*["\']?(\w+)',page))),'| aria-live',cnt('aria-live',page))
    print(' tabindex',cnt('tabindex',page),'keydown/keyup/keypress',cnt(r'key(down|up|press)',js))
    # CSS
    print(' custom props',len(re.findall(r'(?<![\w-])--[\w-]+\s*:',css)),'| @media',re.findall(r'@media[^{]+',css),'| @keyframes',cnt('@keyframes',css))
    print(' grid',cnt(r'display\s*:\s*(inline-)?grid',css),'flex',cnt(r'display\s*:\s*(inline-)?flex',css),'| :focus',cnt(r':focus(?!-)',css),':focus-visible',cnt(':focus-visible',css),'focus-within',cnt(':focus-within',css))
    print(' transition',cnt(r'transition\s*:',css),'animation',cnt(r'animation(-name)?\s*:',css),'box-shadow',cnt('box-shadow',css),'border-radius',cnt('border-radius',css),'gradient',cnt('gradient\(',css),'prefers-color-scheme',cnt('prefers-color-scheme',css),'reduced-motion',cnt('prefers-reduced-motion',css))
    cols=re.findall(r'#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\)',css)
    print(' distinct colour literals',len(set(c.lower().replace(' ','') for c in cols)))
    print(' font-family',sorted(set(re.findall(r'font-family\s*:\s*([^;]+);',css))))
    # JS
    print(' js var',cnt(r'\bvar\s',js,0),'let',cnt(r'\blet\s',js,0),'const',cnt(r'\bconst\s',js,0),'fetch(',cnt(r'fetch\(',js),'async',cnt(r'\basync\b',js),'await',cnt(r'\bawait\b',js),'.then',cnt(r'\.then\(',js),'catch',cnt(r'catch',js))
    ih=[l.strip()[:140] for l in js.split('\n') if 'innerHTML' in l]
    print(' innerHTML',len(ih),ih[:8]); print(' textContent',cnt('textContent',js),'| insertAdjacentHTML',cnt('insertAdjacentHTML',js),'| escape fn',cnt(r'esc(ape)?\w*\(',js))
    print(' catch/err lines',[l.strip()[:120] for l in js.split('\n') if re.search(r'catch|\.ok\b|!res|!r\.ok|error',l)][:6])
