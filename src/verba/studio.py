"""Lightweight local desktop editor for Verba. No host permissions enabled."""
import sys, subprocess, tempfile, threading, queue, re
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .lexer import KEYWORDS
from .tooling import analyze, format_source

class Studio:
    def __init__(self, root):
        self.root=root; self.path=None; self.folder=None; self.saved=''; self.proc=None; self.busy=False; self.events=queue.Queue(); self.pending=None
        root.title('Verba Studio'); root.geometry('1100x720'); root.minsize(700,450)
        root.configure(bg='#171b24'); style=ttk.Style(root); style.theme_use('clam')
        style.configure('TFrame',background='#171b24'); style.configure('TLabel',background='#171b24',foreground='#e2e8f0'); style.configure('TButton',padding=6)
        bar=ttk.Frame(root); bar.pack(fill='x',padx=8,pady=6)
        for label,cmd in [('New',self.new),('Open',self.open),('Project',self.project),('Save',self.save),('Format',self.format),('Check',self.check),('Run',self.run),('Stop',self.stop)]: ttk.Button(bar,text=label,command=cmd).pack(side='left',padx=2)
        panes=ttk.Panedwindow(root,orient='horizontal'); panes.pack(fill='both',expand=True,padx=8)
        side=ttk.Frame(panes); panes.add(side,weight=1); ttk.Label(side,text='PROJECT / .vrb').pack(anchor='w'); self.tree=ttk.Treeview(side,show='tree'); self.tree.pack(fill='both',expand=True); self.tree.bind('<Double-1>',self.open_tree)
        right=ttk.Panedwindow(panes,orient='vertical'); panes.add(right,weight=5)
        editor=ttk.Frame(right); right.add(editor,weight=5)
        self.lines=tk.Text(editor,width=5,bg='#202632',fg='#8290a5',font=('Consolas',12),state='disabled',takefocus=False); self.lines.pack(side='left',fill='y')
        self.text=tk.Text(editor,undo=True,wrap='none',bg='#10141c',fg='#e2e8f0',insertbackground='white',font=('Consolas',12),padx=8,pady=8); self.text.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(editor,command=self.scroll); scroll.pack(side='right',fill='y'); self.text.configure(yscrollcommand=lambda a,b:(scroll.set(a,b),self.lines.yview_moveto(a)))
        self.text.tag_configure('keyword',foreground='#93c5fd'); self.text.tag_configure('literal',foreground='#86efac'); self.text.tag_configure('comment',foreground='#8290a5'); self.text.tag_configure('error',underline=True,foreground='#fca5a5')
        self.text.bind('<<Modified>>',self.changed); self.text.bind('<Tab>',self.tab); self.text.bind('<Return>',self.indent)
        bottom=ttk.Frame(right); right.add(bottom,weight=2); ttk.Label(bottom,text='RUN / DIAGNOSTICS').pack(anchor='w'); self.console=tk.Text(bottom,height=8,bg='#10141c',fg='#cbd5e1',font=('Consolas',11),state='disabled'); self.console.pack(fill='both',expand=True)
        self.status=ttk.Label(root,text='Ready'); self.status.pack(fill='x',padx=8,pady=5)
        for key,cmd in [('<Control-s>',self.save),('<Control-o>',self.open),('<Control-n>',self.new),('<F5>',self.run)]: root.bind(key,lambda e,c=cmd:(c(),'break')[1])
        root.protocol('WM_DELETE_WINDOW',self.close); root.after(50,self.poll); self.replace('say text Hello Verba end text\n')
    def source(self): return self.text.get('1.0','end-1c')
    def replace(self,s):
        self.text.delete('1.0','end'); self.text.insert('1.0',s); self.text.edit_reset(); self.saved=s; self.refresh()
    def scroll(self,*args): self.text.yview(*args); self.lines.yview(*args)
    def tab(self,e): self.text.insert('insert','    '); return 'break'
    def indent(self,e):
        line=self.text.get('insert linestart','insert'); n=len(line)-len(line.lstrip(' ')); self.text.insert('insert','\n'+' '*n); return 'break'
    def changed(self,e=None):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            if self.pending: self.root.after_cancel(self.pending)
            self.pending=self.root.after(180,self.refresh)
    def refresh(self):
        self.pending=None; s=self.source(); self.lines.configure(state='normal'); self.lines.delete('1.0','end'); self.lines.insert('1.0','\n'.join(str(i) for i in range(1,s.count('\n')+2))); self.lines.configure(state='disabled'); self.lines.yview_moveto(self.text.yview()[0])
        for tag in ('keyword','literal','comment','error'): self.text.tag_remove(tag,'1.0','end')
        for i,line in enumerate(s.splitlines(),1):
            for m in re.finditer(r'\bnote(?:\s.*|$)|\btext(?:\s.*?\bend text\b|\s.*|$)|\b[A-Za-z][A-Za-z0-9]*\b|\b[0-9]+\b',line):
                v=m.group(); tag='comment' if v=='note' or v.startswith('note ') else 'literal' if v.startswith('text ') or v.isdigit() else 'keyword' if v in KEYWORDS else None
                if tag: self.text.tag_add(tag,f'{i}.{m.start()}',f'{i}.{m.end()}')
        self.root.title('Verba Studio | '+(self.path.name if self.path else 'Untitled.vrb')+(' *' if s!=self.saved else ''))
    def confirm(self):
        if self.source()==self.saved: return True
        ans=messagebox.askyesnocancel('Unsaved changes','Save changes?'); return False if ans is None else self.save() if ans else True
    def new(self):
        if self.confirm(): self.path=None; self.replace('')
    def open(self):
        p=filedialog.askopenfilename(filetypes=[('Verba','*.vrb'),('All files','*')]);
        if p: self.load(Path(p))
    def load(self,p):
        if not self.confirm(): return
        try:
            with p.open('rb') as f: data=f.read(1048577)
            if len(data)>1048576: raise ValueError('Source exceeds 1 MiB')
            s=data.decode('utf-8'); self.path=p; self.replace(s)
        except (OSError,ValueError) as e: messagebox.showerror('Open failed',str(e))
    def save(self):
        p=self.path or filedialog.asksaveasfilename(defaultextension='.vrb',filetypes=[('Verba','*.vrb')]);
        if not p: return False
        try: self.path=Path(p); self.path.write_text(self.source(),encoding='utf-8'); self.saved=self.source(); self.refresh(); return True
        except OSError as e: messagebox.showerror('Save failed',str(e)); return False
    def project(self):
        p=filedialog.askdirectory();
        if p: self.folder=Path(p); self.populate()
    def populate(self):
        self.tree.delete(*self.tree.get_children()); self.paths={}
        from itertools import islice
        for p in sorted(islice(self.folder.rglob('*.vrb'),1000)):
            key=self.tree.insert('', 'end',text=str(p.relative_to(self.folder))); self.paths[key]=p
    def open_tree(self,e=None):
        key=self.tree.focus()
        if key in getattr(self,'paths',{}): self.load(self.paths[key])
    def output(self,s,clear=False):
        self.console.configure(state='normal');
        if clear: self.console.delete('1.0','end')
        self.console.insert('end',s); self.console.see('end'); self.console.configure(state='disabled')
    def check(self):
        try: issues=analyze(self.source()); self.output('\n'.join(f"{d['line']}:{d['column']} {d['message']}" for d in issues) or 'No diagnostics',True)
        except (ValueError,RecursionError) as e: self.output(str(e),True); return
        self.text.tag_remove('error','1.0','end')
        for d in issues:
            if d['severity']==1: self.text.tag_add('error',f"{d['line']}.0",f"{d['line']}.end")
    def format(self):
        try:
            s=format_source(self.source()); self.text.delete('1.0','end'); self.text.insert('1.0',s); self.refresh()
        except Exception as e: self.output(str(e),True)
    def run(self):
        if self.busy: return
        s=self.source(); self.busy=True; self.output('',True); self.status.configure(text='Running (10-second limit)')
        def worker():
            try:
                with tempfile.TemporaryDirectory() as d:
                    p=Path(d)/'main.vrb'; p.write_text(s,encoding='utf-8')
                    self.proc=subprocess.Popen([sys.executable,'-m','verba',str(p)],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
                    try: out,_=self.proc.communicate(timeout=10)
                    except subprocess.TimeoutExpired: self.proc.kill(); out,_=self.proc.communicate(); out+=b'\nExecution timed out\n'
                    self.events.put((out[:1048576].decode('utf-8','replace'),self.proc.returncode))
            except Exception as e: self.events.put((str(e),1))
        threading.Thread(target=worker,daemon=True).start()
    def stop(self):
        if self.proc and self.proc.poll() is None: self.proc.kill()
    def poll(self):
        try:
            s,code=self.events.get_nowait(); self.output(s+f'\nProcess exited: {code}\n'); self.busy=False; self.proc=None; self.status.configure(text='Ready')
        except queue.Empty: pass
        self.root.after(50,self.poll)
    def close(self):
        if self.confirm(): self.stop(); self.root.destroy()

def main():
    root=tk.Tk(); Studio(root); root.mainloop()
