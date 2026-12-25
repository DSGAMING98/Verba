"""Opt-in loopback networking; bounded TCP and HTTP client operations."""
import socket
import http.client
from .structures import Array
from .runtime import RuntimeFault
from .fileops import array

class NetworkEngine:
    def __init__(self, enabled=False): self.enabled=enabled
    def op(self,name,args,token):
        try:
            if not self.enabled: raise ValueError('Networking disabled')
            if not isinstance(args,Array): raise ValueError('Expected argument list')
            a=list(args)
            if len(a)<2 or a[0] not in ('127.0.0.1','::1') or type(a[1]) is not int or not 1<=a[1]<=65535: raise ValueError('Expected loopback address and port')
            host,port=a[:2]
            if name=='tcp' and len(a)==3 and type(a[2]) is str:
                data=a[2].encode('utf-8')
                if len(data)>65536: raise ValueError('Request too large')
                with socket.create_connection((host,port),timeout=1) as s:
                    s.sendall(data); s.shutdown(socket.SHUT_WR)
                    return s.recv(65536).decode('utf-8')
            if name in ('get','post') and len(a)==(3 if name=='get' else 4) and type(a[2]) is str and a[2].startswith('/') and not a[2].startswith('//') and len(a[2])<=2048:
                body=None if name=='get' else a[3]
                if body is not None and (type(body) is not str or len(body.encode('utf-8'))>65536): raise ValueError('Invalid body')
                conn=http.client.HTTPConnection(host,port,timeout=1)
                try:
                    conn.request(name.upper(),a[2],body=None if body is None else body.encode('utf-8'))
                    response=conn.getresponse(); data=response.read(65537)
                    if len(data)>65536: raise ValueError('Response too large')
                    return array([response.status,data.decode('utf-8')])
                finally: conn.close()
            raise ValueError('Unknown operation or invalid arguments')
        except (ValueError,TypeError,OSError,http.client.HTTPException) as e:
            raise RuntimeFault(str(e),token,'NetworkError') from None
