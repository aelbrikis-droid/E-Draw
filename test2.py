import asyncio
from server import api_jog, JogReq, state

async def main():
    try:
        req = JogReq(axis="X", dist=10, speed=40)
        res = await api_jog(req)
        print(res)
    except Exception as e:
        import traceback
        traceback.print_exc()

asyncio.run(main())
