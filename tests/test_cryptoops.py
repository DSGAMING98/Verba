import unittest, hashlib
from types import SimpleNamespace
from verba.cryptoops import CryptoEngine
from verba.fileops import array
from verba.runtime import RuntimeFault
from verba.interpreter import Interpreter
class CryptoTests(unittest.TestCase):
    def op(self,n,*a): return CryptoEngine().op(n,array(a),SimpleNamespace(line=1,column=1))
    def test_hash(self):
        for n in ('sha256','sha512','sha3_256','blake2b'):
            self.assertEqual(self.op(n,'abc'),hashlib.new(n,b'abc').hexdigest())
        self.assertEqual(self.op('sha256','abc'),'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
    def test_hmac(self):
        key='0b'*20; tag=self.op('hmacsha256',key,'Hi There')
        self.assertEqual(tag,'b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7')
        self.assertTrue(self.op('verifyhmac',key,'Hi There',tag)); self.assertFalse(self.op('verifyhmac',key,'changed',tag))
    def test_random(self):
        self.assertEqual(len(bytes.fromhex(self.op('randomhex',32))),32)
        for _ in range(20): self.assertIn(self.op('randomint',7),range(7))
    def test_kdf(self):
        salt='ab'*16
        self.assertEqual(self.op('pbkdf2','password',salt,100000),hashlib.pbkdf2_hmac('sha256',b'password',bytes.fromhex(salt),100000).hex())
    def test_aes(self):
        key='01'*32; blob=self.op('encrypt',key,'hello ಕ')
        self.assertEqual(self.op('decrypt',key,blob),'hello ಕ')
        for k,b in [('02'*32,blob),(key,blob[:-2]+('00' if blob[-2:]!='00' else '01'))]:
            with self.assertRaises(RuntimeFault): self.op('decrypt',k,b)
    def test_invalid(self):
        for n,a in [('randomhex',(0,)),('randomint',(True,)),('pbkdf2',('p','00',100000)),('hmacsha256',('zz','a')),('encrypt',('00','a'))]:
            with self.assertRaises(RuntimeFault): self.op(n,*a)
    def test_language(self):
        out=[]; Interpreter(output_fn=out.append).run('say cryptoop text sha256 end text with list text abc end text')
        self.assertEqual(out,[self.op('sha256','abc')])
