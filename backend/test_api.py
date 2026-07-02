import asyncio, httpx, json

async def run():
    async with httpx.AsyncClient(timeout=60.0) as client:
        print("Creating room...")
        r = await client.post('http://localhost:8000/api/rooms/create', json={
            'business_type': 'Coffee Shop',
            'city': 'Austin, TX'
        })
        print(r.status_code, r.text)
        data = r.json()
        room_id = data['room_id']
        
        print(f"Connecting to stream for room {room_id}...")
        async with client.stream('GET', f'http://localhost:8000/api/rooms/{room_id}/stream') as response:
            async for line in response.aiter_lines():
                if line:
                    print(line)

asyncio.run(run())
