import httpx
import json
import asyncio
import sys

async def main():
    print("Creating room...")
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            "http://127.0.0.1:8000/api/rooms/create",
            json={"business_type": "Coffee Shop", "city": "Bangkok", "user_locale": "en", "user_country": "US"}
        )
        data = resp.json()
        room_id = data["room_id"]
        print(f"Room ID: {room_id}")

        print("Streaming SSE...")
        async with client.stream("GET", f"http://127.0.0.1:8000/api/rooms/{room_id}/stream") as stream:
            async for line in stream.aiter_lines():
                if line:
                    print(line)
                
                if "Agent pipeline error" in line or "error" in line or "status" in line:
                    sys.stdout.flush()

if __name__ == "__main__":
    asyncio.run(main())
