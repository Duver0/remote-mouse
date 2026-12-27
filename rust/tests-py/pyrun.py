import sys,threading,time,asyncio
sys.path.insert(0,__import__('os').environ.get('REPO', __import__('os').path.join(__import__('os').path.dirname(__file__), '..', '..')))  # raíz del repo: código Python de referencia
from server import *; from winput import FakeBackend
class B(FakeBackend):
    def out(s,*a): print(*a,flush=True)
    def move(s,x,y): s.out('move',x,y)
    def button(s,b,d): s.out('button',b,str(d).lower())
    def scroll(s,d): s.out('scroll',d)
    def text(s,v): v.encode('utf-16-le'); s.out('text',','.join(str(ord(c)) for c in v))
    def combo(s,k): s.out('combo','+'.join(k))
p=Pairing(sys.argv[1]); sv=Server(B(),p,'127.0.0.1',int(sys.argv[2])); sv.start_in_thread()
print(p.code,file=sys.stderr,flush=True)
for _ in sys.stdin: sv.revoke_all()
