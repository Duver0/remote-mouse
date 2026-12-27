import asyncio,aiohttp,json,subprocess,sys,tempfile
PY=[sys.executable,'tests-py/pyrun.py']; RS=['target/debug/RemoteMouse']
async def go(cmd,f,port,tok=None):
    pr=subprocess.Popen(cmd+[f,str(port)],stdin=-1,stdout=-3,stderr=-1,text=True); code=pr.stderr.readline().strip(); await asyncio.sleep(.5)
    async with aiohttp.ClientSession() as c:
        w=await c.ws_connect(f'http://127.0.0.1:{port}/ws'); await w.send_json({'token':tok} if tok else {'pair':code}); m=await w.receive(); pr.kill()
        return json.loads(m.data) if m.type==aiohttp.WSMsgType.TEXT else w.close_code
async def main():
    for n,a,b,p in [('Python->Rust',PY,RS,9301),('Rust->Python',RS,PY,9303)]:
        f=tempfile.mkdtemp()+'/devices.json'; t=(await go(a,f,p))['token']; print(n,await go(b,f,p+1,t))
    f=tempfile.mkdtemp()+'/devices.json'
    for bad in ['','{"a":1}','[1,2]','\ufeff[]']:
        open(f,'w').write(bad); print(repr(bad),(await go(RS,f,9310))['t'])
asyncio.run(main())
