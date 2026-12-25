"""Offline exact-version dependency resolver and reproducible lock manifests."""
import hashlib
import json
import re
from pathlib import Path

NAME = re.compile(r'[a-z][a-z0-9-]{0,63}\Z')
VERSION = re.compile(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z')

def manifest(path):
    with Path(path).open('rb') as f:
        data = f.read(65537)
    if len(data)>65536: raise ValueError('Manifest too large')
    obj=json.loads(data)
    if not isinstance(obj,dict): raise ValueError('Expected manifest object')
    name,version=obj.get('name'),obj.get('version')
    deps=obj.get('dependencies',{})
    if not isinstance(name,str) or not NAME.fullmatch(name): raise ValueError('Invalid package name')
    if not isinstance(version,str) or not VERSION.fullmatch(version): raise ValueError('Invalid version')
    if not isinstance(deps,dict) or len(deps)>128: raise ValueError('Invalid dependencies')
    for n,v in deps.items():
        if not NAME.fullmatch(n) or not isinstance(v,str) or not VERSION.fullmatch(v): raise ValueError('Expected exact dependency version')
    return obj

def resolve(project, registry):
    project=Path(project).resolve(strict=True); registry=Path(registry).resolve(strict=True)
    root=manifest(project/'verba.json'); selected={}; active=set(); result=[]
    def visit(name,version):
        if name in active: raise ValueError('Dependency cycle: '+name)
        if name in selected:
            if selected[name]!=version: raise ValueError('Version conflict: '+name)
            return
        if len(selected)>=128 or len(active)>=32: raise ValueError('Dependency limit exceeded')
        folder=(registry/name/version).resolve(strict=True)
        if not folder.is_relative_to(registry): raise ValueError('Package escapes registry')
        mf=(folder/'verba.json').resolve(strict=True)
        if not mf.is_relative_to(folder): raise ValueError('Manifest escapes package')
        obj=manifest(mf)
        if (obj['name'],obj['version'])!=(name,version): raise ValueError('Package identity mismatch')
        selected[name]=version; active.add(name)
        for n,v in sorted(obj.get('dependencies',{}).items()): visit(n,v)
        active.remove(name)
        files={}; total=0
        for p in sorted(folder.rglob('*.vrb')):
            if p.is_symlink() or not p.resolve().is_relative_to(folder): raise ValueError('Invalid package source path')
            if len(files)>=128: raise ValueError('Package file limit exceeded')
            with p.open('rb') as f: data=f.read(262145)
            total+=len(data)
            if len(data)>262144 or total>1048576: raise ValueError('Package source limit exceeded')
            files[p.relative_to(folder).as_posix()]=hashlib.sha256(data).hexdigest()
        result.append({'name':name,'version':version,'manifest_sha256':hashlib.sha256(mf.read_bytes()).hexdigest(),'files':files})
    for n,v in sorted(root.get('dependencies',{}).items()): visit(n,v)
    return {'format':1,'project':root['name'],'version':root['version'],'packages':result}

def main(argv=None):
    import argparse
    p=argparse.ArgumentParser(prog='verba package'); p.add_argument('action',choices=['lock','verify']); p.add_argument('--project',default='.'); p.add_argument('--registry',required=True)
    args=p.parse_args(argv)
    try:
        lock=resolve(args.project,args.registry); target=Path(args.project)/'verba.lock.json'
        if args.action=='lock':
            if target.is_symlink(): raise ValueError('Lock path is a symlink')
            target.write_text(json.dumps(lock,indent=2,sort_keys=True)+'\n',encoding='utf-8')
        elif json.loads(target.read_text(encoding='utf-8'))!=lock: raise ValueError('Lock mismatch')
        print(f'{args.action}: {len(lock["packages"])} packages'); return 0
    except (OSError,ValueError) as exc:
        print(str(exc),file=__import__('sys').stderr); return 1
