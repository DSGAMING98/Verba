"""Interpreter-local SQLite connection with explicit transaction control."""
import sqlite3
from .fileops import array
from .structures import Array
from .runtime import RuntimeFault

class DatabaseEngine:
    def __init__(self): self.connection=None
    def op(self,name,args,token):
        try:
            if not isinstance(args,Array): raise ValueError('Expected argument list')
            a=list(args)
            if name=='open' and not a:
                if self.connection is not None: raise ValueError('Database already open')
                self.connection=sqlite3.connect(':memory:',isolation_level=None)
                self.connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,1048576)
                self.connection.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH,65536)
                self.connection.set_authorizer(lambda action,*rest: sqlite3.SQLITE_DENY if action in (sqlite3.SQLITE_ATTACH,sqlite3.SQLITE_DETACH,sqlite3.SQLITE_PRAGMA) else sqlite3.SQLITE_OK)
                return True
            c=self.connection
            if c is None: raise ValueError('Database not open')
            if name=='close' and not a:
                c.close(); self.connection=None; return True
            if name in ('begin','commit','rollback') and not a:
                c.execute(name.upper()); return True
            if name=='active' and not a: return c.in_transaction
            if name in ('execute','query') and len(a)==2 and type(a[0]) is str and isinstance(a[1],Array):
                params=list(a[1])
                if any(x is not None and type(x) not in (str,int,float,bool) for x in params): raise ValueError('Expected scalar SQL parameters')
                budget=[1000]
                def progress():
                    budget[0]-=1; return budget[0]<=0
                c.set_progress_handler(progress,1000)
                try:
                    cur=c.execute(a[0],params)
                    if name=='execute': return cur.rowcount
                    rows=cur.fetchmany(1001)
                    if len(rows)>1000: raise ValueError('Row limit exceeded')
                    if any(type(v) is bytes for row in rows for v in row): raise ValueError('Binary results unsupported')
                    if sum(len(str(v)) for row in rows for v in row)>1048576: raise ValueError('Result limit exceeded')
                    return array(array(row) for row in rows)
                finally: c.set_progress_handler(None,0)
            raise ValueError('Unknown database operation or invalid arguments')
        except (sqlite3.Error,ValueError,TypeError,OverflowError) as e:
            raise RuntimeFault(str(e),token,'DatabaseError') from None
