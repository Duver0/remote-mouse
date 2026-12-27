# telefono que desaparece sin cerrar (sin responder ping) con boton presionado; y lock-step de carga
import asyncio,aiohttp,json,subprocess,sys,time,tempfile
async def one(cmd,port):
    d=tempfile.mkdtemp(); pr=subprocess.Popen(cmd+[d+'/devices.json',str(port)],stdin=-1,stdout=open(d+'/o','w'),stderr=-1,text=True); code=pr.stderr.readline().strip(); await asyncio.sleep(.5)
    async with aiohttp.ClientSession() as c:
        w=await c.ws_connect(f'http://127.0.0.1:{port}/ws',autoping=False); await w.send_json({'pair':code}); tok=(await w.receive_json())['token']
        await w.send_json({'t':'button','b':'left','down':True}); w._response.connection.transport.pause_reading()
        t=time.time()
        while 'button left false' not in open(d+'/o').read() and time.time()-t<70: await asyncio.sleep(.5)
        print(cmd[-1],'suelta el boton sin red tras',round(time.time()-t),'s')
        w2=await c.ws_connect(f'http://127.0.0.1:{port}/ws'); await w2.send_json({'token':tok}); await w2.receive_json()
        t=time.time()
        for i in range(20000): await w2.send_str('{"t":"move","dx":1,"dy":1}')
        await w2.send_str('{"t":"volume","level":0.2}'); await w2.receive_json(); print('  20000 mensajes en',round(time.time()-t,2),'s')
    pr.kill()
async def main(): await asyncio.gather(one([sys.executable,'tests-py/pyrun.py'],9201),one(['target/debug/RemoteMouse'],9202))
asyncio.run(main())
