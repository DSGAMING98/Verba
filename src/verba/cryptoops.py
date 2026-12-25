"""Bounded cryptographic primitives; hex encoding for binary values."""
import hashlib
import hmac
import secrets
from .structures import Array
from .runtime import RuntimeFault

LIMIT=1048576

def data(s):
    if type(s) is not str or len(s)>LIMIT: raise ValueError('Expected bounded text')
    b=s.encode('utf-8')
    if len(b)>LIMIT: raise ValueError('Text too large')
    return b

def binary(s):
    if type(s) is not str or len(s)>2*(LIMIT+28) or len(s)%2 or any(c not in '0123456789abcdefABCDEF' for c in s): raise ValueError('Expected hex')
    return bytes.fromhex(s)

class CryptoEngine:
    def op(self,name,args,token):
        try:
            if not isinstance(args,Array): raise ValueError('Expected argument list')
            a=list(args)
            if name in ('sha256','sha512','sha3_256','blake2b') and len(a)==1:
                return hashlib.new(name,data(a[0])).hexdigest()
            if name=='hmacsha256' and len(a)==2:
                return hmac.digest(binary(a[0]),data(a[1]),'sha256').hex()
            if name=='verifyhmac' and len(a)==3:
                return hmac.compare_digest(hmac.digest(binary(a[0]),data(a[1]),'sha256'),binary(a[2]))
            if name=='randomhex' and len(a)==1 and type(a[0]) is int and 1<=a[0]<=4096:
                return secrets.token_hex(a[0])
            if name=='randomint' and len(a)==1 and type(a[0]) is int and 1<=a[0]<=2**64:
                return secrets.randbelow(a[0])
            if name=='pbkdf2' and len(a)==3 and type(a[2]) is int and 100000<=a[2]<=1000000:
                salt=binary(a[1])
                if not 16<=len(salt)<=64: raise ValueError('Salt must be 16 to 64 bytes')
                return hashlib.pbkdf2_hmac('sha256',data(a[0]),salt,a[2],dklen=32).hex()
            if name in ('encrypt','decrypt') and len(a)==2:
                try:
                    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
                    from cryptography.exceptions import InvalidTag
                except ImportError: raise ValueError('AES-GCM requires the optional cryptography package') from None
                key=binary(a[0])
                if len(key)!=32: raise ValueError('Expected 32-byte AES key')
                cipher=AESGCM(key)
                if name=='encrypt':
                    nonce=secrets.token_bytes(12)
                    return (nonce+cipher.encrypt(nonce,data(a[1]),None)).hex()
                blob=binary(a[1])
                if len(blob)<28: raise ValueError('Invalid ciphertext')
                try: return cipher.decrypt(blob[:12],blob[12:],None).decode('utf-8')
                except InvalidTag: raise ValueError('Authentication failed') from None
            raise ValueError('Unknown operation or invalid arguments')
        except (ValueError,TypeError,OverflowError,OSError) as e:
            raise RuntimeFault(str(e),token,'CryptoError') from None
