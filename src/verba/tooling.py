"""Conservative formatting, diagnostics and minimal stdio LSP."""
import argparse
import json
import sys
from pathlib import Path
from .lexer import scan, SyntaxFault, KEYWORDS
from .parser import parse

def format_source(source):
    parse(source)
    # Preserve every nonblank line, including trailing literal whitespace.
    result='\n'.join(line if line.strip() else '' for line in source.splitlines())+'\n' if source else ''
    parse(result)
    return result

def analyze(source):
    try: tree=parse(source)
    except SyntaxFault as e:
        return [{'line':e.line,'column':e.column,'severity':1,'message':str(e)}]
    issues=[]
    def walk(node):
        if node.kind in ('program','block'):
            ended=False
            for child in node.children:
                if ended: issues.append({'line':child.token.line,'column':child.token.column,'severity':2,'message':'Unreachable statement after unconditional control transfer'})
                if child.kind in ('return','throw','raise','break','continue'): ended=True
        for child in node.children: walk(child)
    walk(tree)
    for i,line in enumerate(source.splitlines(),1):
        if len(line)>120: issues.append({'line':i,'column':121,'severity':2,'message':'Line exceeds 120 characters'})
    return issues

def serve(inp,out):
    docs={}; shutdown=False
    def send(obj):
        data=json.dumps(obj,ensure_ascii=True).encode(); out.write(f'Content-Length: {len(data)}\r\n\r\n'.encode()+data); out.flush()
    def publish(uri):
        diagnostics=[]
        for d in analyze(docs[uri]):
            p={'line':max(0,d['line']-1),'character':max(0,d['column']-1)}
            diagnostics.append({'range':{'start':p,'end':p},'severity':d['severity'],'source':'verba','message':d['message']})
        send({'jsonrpc':'2.0','method':'textDocument/publishDiagnostics','params':{'uri':uri,'diagnostics':diagnostics}})
    while True:
        headers={}
        while True:
            line=inp.readline(8192)
            if not line: return 0 if shutdown else 1
            if line in (b'\r\n',b'\n'): break
            if b':' not in line: return 1
            k,v=line.split(b':',1); headers[k.lower()]=v.strip()
        try:
            n=int(headers[b'content-length'])
            if not 0<n<=1048576: return 1
            msg=json.loads(inp.read(n)); method=msg.get('method'); p=msg.get('params') or {}; result=None
            if method=='exit': return 0 if shutdown else 1
            if method=='initialize': result={'capabilities':{'textDocumentSync':1,'completionProvider':{},'documentFormattingProvider':True}}
            elif method=='shutdown': shutdown=True
            elif method=='textDocument/didOpen':
                d=p['textDocument']; docs[d['uri']]=d['text']; publish(d['uri'])
            elif method=='textDocument/didChange':
                uri=p['textDocument']['uri']; docs[uri]=p['contentChanges'][-1]['text']; publish(uri)
            elif method=='textDocument/didClose':
                uri=p['textDocument']['uri']; docs.pop(uri,None); send({'jsonrpc':'2.0','method':'textDocument/publishDiagnostics','params':{'uri':uri,'diagnostics':[]}})
            elif method=='textDocument/completion': result=[{'label':k,'kind':14} for k in sorted(KEYWORDS)]
            elif method=='textDocument/formatting':
                source=docs[p['textDocument']['uri']]; formatted=format_source(source); lines=source.split('\n'); result=[] if formatted==source else [{'range':{'start':{'line':0,'character':0},'end':{'line':len(lines)-1,'character':len(lines[-1].encode('utf-16-le'))//2}},'newText':formatted}]
            elif 'id' in msg:
                send({'jsonrpc':'2.0','id':msg['id'],'error':{'code':-32601,'message':'Method not found'}}); continue
            if 'id' in msg: send({'jsonrpc':'2.0','id':msg['id'],'result':result})
        except (ValueError,KeyError,TypeError,IndexError,SyntaxFault,RecursionError):
            if isinstance(locals().get('msg'),dict) and 'id' in msg: send({'jsonrpc':'2.0','id':msg['id'],'error':{'code':-32602,'message':'Invalid parameters'}})

def main(command,argv):
    if command=='lsp': return serve(sys.stdin.buffer,sys.stdout.buffer)
    p=argparse.ArgumentParser(prog='verba '+command); p.add_argument('file'); p.add_argument('--check',action='store_true'); a=p.parse_args(argv)
    try:
        path=Path(a.file); source=path.read_bytes().decode('utf-8')
        if command=='format':
            formatted=format_source(source)
            if a.check: return int(formatted!=source)
            path.write_bytes(formatted.encode('utf-8')); return 0
        issues=analyze(source)
        for d in issues: print(f"{a.file}:{d['line']}:{d['column']}: {d['message']}")
        return int(bool(issues))
    except (OSError,UnicodeError,SyntaxFault,RecursionError) as e: print(str(e),file=sys.stderr); return 1
