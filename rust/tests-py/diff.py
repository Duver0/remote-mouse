import asyncio,aiohttp,json,subprocess,tempfile,os,sys
S=json.dumps
MSGS=[S({"t":"move","dx":9999,"dy":-3}),'{"t":"move","dx":2.5,"dy":-3.5}','{"t":"move","dx":"x","dy":0}','{"t":"move","dx":NaN,"dy":1}','{"t":"move","dx":1e999,"dy":1}','{"t":"move","dx":1}','{"t":"move","dx":true,"dy":0}',
'[1]','["mute"]','basura','null','{"t":"zzz"}','{}','{"t":"scroll","dy":-5000}','{"t":"scroll","dy":120,"extra":1}',
S({"t":"text","v":"hola ñ😀\n"},ensure_ascii=False),S({"t":"text","v":"ñ"*1000}),S({"t":"text","v":"ñ"*1001}),S({"t":"text","v":"😀"*1000},ensure_ascii=False),'{"t":"text","v":"a\\ud83d"}','{"t":"text","v":""}','{"t":"text","v":5}',
S({"t":"combo","keys":["cmd"]}),S({"t":"combo","keys":["win","d"]}),S({"t":"combo","keys":[]}),S({"t":"combo","keys":["a"]*5}),S({"t":"combo","keys":["a"]*6}),S({"t":"combo","keys":["f12"]}),S({"t":"combo","keys":["f13"]}),S({"t":"combo","keys":["f0"]}),S({"t":"combo","keys":["A"]}),S({"t":"combo","keys":"ab"}),
S({"t":"button","b":"middle","down":True}),S({"t":"button","b":"left","down":1}),S({"t":"button","b":"left","down":True}),S({"t":"button","b":"left","down":True}),S({"t":"button","b":"right","down":True}),S({"t":"button","b":"right","down":False})]
async def run(cmd,port):
    d=tempfile.mkdtemp(); dev=d+'/x/devices.json'; R={}
    pr=subprocess.Popen(cmd+[dev,str(port)],stdin=-1,stdout=open(d+'/out','w'),stderr=-1,text=True)
    code=pr.stderr.readline().strip(); await asyncio.sleep(.5); U=f'http://127.0.0.1:{port}'
    out=lambda:open(d+'/out').read().splitlines()
    async with aiohttp.ClientSession() as c:
        for p in ['/','/icon.png','/icon-square.png','/show','/nada','/../server.py']:
            r=await c.get(U+p); R['GET '+p]=(r.status,r.headers.get('Content-Type') if r.status==200 else '',len(await r.read()) if r.status==200 else 0)
        async def ws(first=None,**k):
            try: w=await c.ws_connect(U+'/ws',**k)
            except aiohttp.WSServerHandshakeError as e: return e.status
            if first is not None: await w.send_str(first)
            return w
        async def closing(w):
            while True:
                m=await w.receive(timeout=15)
                if m.type!=aiohttp.WSMsgType.TEXT: return w.close_code
        for o in ['https://otro.example',U,'https://duver0.github.io','null','https://duver0.github.io.evil.com']:
            w=await ws(origin=o); R['Origin '+o.replace(str(port),'P')]=w if isinstance(w,int) else 'ok'
            if not isinstance(w,int): await w.close()
        for f in ['{"token":"falso"}','{"pair":"falso"}','{"pair":"ñ"}','basura','{}','[]','{"t":"mute"}']:
            R['auth '+f]=await closing(await ws(f))
        t0=asyncio.get_event_loop().time(); R['auth silencio']=(await closing(await ws()),round(asyncio.get_event_loop().time()-t0))
        w=await ws(S({"pair":code})); a=await w.receive_json(); st=await w.receive_json(); R['pair']=(sorted(a),a['t'],len(a['token']),sorted(st),st['volume'])
        R['reuso codigo']=await closing(await ws(S({"pair":code})))
        for i,m in enumerate(MSGS):
            n=len(out()); 
            if m=='["mute"]': pass
            await w.send_str(m); await asyncio.sleep(.06); R[f'{i} {m[:45]}']=[x[:60] for x in out()[n:]]
        for m in ['{"t":"volume","level":5}','{"t":"mute"}','{"t":"volume","level":-1}']:
            await w.send_str(m); s=await w.receive_json(timeout=5); R[m]=(s['volume'],s['muted'])
        n=len(out()); await w.close(); await asyncio.sleep(.2); R['soltar al cerrar']=out()[n:]
        w=await ws(S({"token":a['token']})); await w.receive_json(); await w.send_str('x'*9000); R['>8 KB']=await closing(w)
        w=await ws(S({"token":a['token']})); await w.receive_json(); await w.send_str(S({"t":"button","b":"left","down":True})); await asyncio.sleep(.1); n=len(out()); w._response.connection.transport.abort(); await asyncio.sleep(.3); R['corte TCP']=out()[n:]
        w=await ws(S({"token":a['token']})); await w.receive_json(); pr.stdin.write('\n'); pr.stdin.flush(); R['revocar']=await closing(w); R['token revocado']=await closing(await ws(S({"token":a['token']})))
        R['devices.json']=open(dev).read()
    pr.kill(); return R
async def main():
    a=await run([sys.executable,'tests-py/pyrun.py'],9101); b=await run(['target/debug/RemoteMouse'],9102); d=0
    for k in a:
        if a[k]!=b[k]: d+=1; print('DIF',k,'\n   py  ',a[k],'\n   rust',b[k])
    print(len(a),'casos,',d,'diferencias')
asyncio.run(main())
