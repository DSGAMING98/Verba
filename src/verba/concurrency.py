"""Isolated interpreter workers and explicitly shared synchronized integers."""
from threading import Thread, RLock
from queue import Queue, Full, Empty
from .runtime import RuntimeFault

class Atomic:
    def __init__(self,value,token):
        if type(value) is not int: raise RuntimeFault('Expected integer',token)
        self.value=value
        self.lock=RLock()
    def read(self):
        with self.lock: return self.value
    def add(self,value,token):
        if type(value) is not int: raise RuntimeFault('Expected integer',token)
        with self.lock:
            self.value+=value
            return self.value

class Worker:
    def __init__(self,source,shared,token):
        from .interpreter import Interpreter
        if type(source) is not str or not isinstance(shared,(Atomic,Channel)): raise RuntimeFault('Expected source text and atomic or channel',token)
        self.output=[]; self.error=None
        def run():
            try:
                engine=Interpreter(output_fn=self.output.append,max_steps=100000,allow_workers=False,input_fn=lambda *a: (_ for _ in ()).throw(RuntimeError('Worker input disabled')))
                engine.environment.set('shared',shared)
                engine.run(source)
            except Exception as exc: self.error=str(exc)
        self.thread=Thread(target=run,daemon=True); self.thread.start()
    def wait(self,token):
        self.thread.join(5)
        if self.thread.is_alive(): raise RuntimeFault('Worker wait timed out',token)
        if self.error is not None: raise RuntimeFault('Worker failed: '+self.error,token)
        return '\n'.join(self.output)

class Channel:
    def __init__(self,capacity,token):
        if type(capacity) is not int or not 1 <= capacity <= 1024: raise RuntimeFault('Channel capacity must be 1 through 1024',token)
        self.queue=Queue(capacity)
    def send(self,value,token):
        if type(value) not in (int,float,str,bool,type(None)): raise RuntimeFault('Channel requires scalar message',token)
        try: self.queue.put(value,timeout=1)
        except Full: raise RuntimeFault('Channel send timed out',token)
        return value
    def receive(self,token):
        try: return self.queue.get(timeout=1)
        except Empty: raise RuntimeFault('Channel receive timed out',token)
