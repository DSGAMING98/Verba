"""Unicode code-point operations and bounded regular-expression inputs."""
import re
import unicodedata as ud
from .structures import Array
from .runtime import RuntimeFault

def textop(name,args,token):
    try:
        if type(name) is not str or not isinstance(args,Array): raise ValueError('Expected operation and list')
        a=list(args)
        def strings(n):
            if len(a)!=n or any(type(x) is not str for x in a): raise ValueError('Expected string arguments')
        def array(items):
            result=Array()
            for item in items: result.append(item)
            return result
        unary={'upper':str.upper,'lower':str.lower,'casefold':str.casefold,'trim':str.strip,'reverse':lambda s:s[::-1],'utf8length':lambda s:len(s.encode('utf-8')),'codepoints':lambda s:array(map(ord,s))}
        if name in unary: strings(1); return unary[name](a[0])
        if name=='normalize':
            strings(2); return ud.normalize(a[0],a[1])
        if name=='character':
            if len(a)!=1 or type(a[0]) is not int or not 0<=a[0]<=0x10ffff or 0xd800<=a[0]<=0xdfff: raise ValueError('Invalid Unicode scalar')
            return chr(a[0])
        if name=='split': strings(2); return array(a[0].split(a[1]))
        if name=='replace': strings(3); return a[0].replace(a[1],a[2])
        if name in ('startswith','endswith','find'):
            strings(2); return getattr(a[0],name)(a[1])
        if name in ('regexmatch','regexsearch','regexfind','regexreplace'):
            strings(3 if name=='regexreplace' else 2)
            if len(a[0])>256 or len(a[1])>4096: raise ValueError('Regex input limit exceeded')
            # Restrict to a flat pattern subset: no groups, alternation, or backreferences.
            if any(c in a[0] for c in '()|\\') or sum(a[0].count(c) for c in '*+?{')>1 or '{' in a[0]: raise ValueError('Unsupported regex construct')
            p=re.compile(a[0]); s=a[1]
            if name=='regexmatch': return p.fullmatch(s) is not None
            if name=='regexsearch': return p.search(s) is not None
            if name=='regexfind': return array(p.findall(s))
            return p.sub(lambda _:a[2],s)
        raise ValueError('Unknown string operation')
    except (ValueError,TypeError,UnicodeError,re.error,OverflowError) as e:
        raise RuntimeFault(str(e),token,'StringError') from None
