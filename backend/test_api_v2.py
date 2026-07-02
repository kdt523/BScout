import asyncio, httpx, json, sys

async def run():
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            print("Creating room...", flush=True)
            r = await client.post('http://localhost:8000/api/rooms/create', json={
                'business_type': 'Coffee Shop',
                'city': 'Austin, TX'
            })
            print(f"Status: {r.status_code}", flush=True)
            if r.status_code != 200:
                print(r.text, flush=True)
                return
                
            data = r.json()
            room_id = data['room_id']
            print(f"Room created: {room_id}. Connecting to stream...", flush=True)
            
            # Read from stream for up to 60 seconds
            async with client.stream('GET', f'http://localhost:8000/api/rooms/{room_id}/stream') as response:
                try:
                    async with asyncio.timeout(60.0):
                        async for line in response.aiter_lines():
                            if line and line.strip() != ": ping":
                                print(f"EVENT: {line}", flush=True)
                except asyncio.TimeoutError:
                    print("Stream read timed out after 60s.", flush=True)
    except Exception as e:
        print(f"Error: {e}", flush=True)

asyncio.run(run())
