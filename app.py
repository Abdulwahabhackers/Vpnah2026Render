import os
import subprocess
import urllib.request
import zipfile
import asyncio
import aiohttp
from aiohttp import web

XRAY_URL = "https://github.com/XTLS/Xray-core/releases/latest/download/Xray-linux-64.zip"
XRAY_DIR = "/tmp/xray"
XRAY_PORT = 8080
CONFIG_PATH = "config.json"

def setup_xray():
    if not os.path.exists(f"{XRAY_DIR}/xray"):
        os.makedirs(XRAY_DIR, exist_ok=True)
        zip_path = "/tmp/xray.zip"
        print("Downloading Xray-core...")
        urllib.request.urlretrieve(XRAY_URL, zip_path)
        with zipfile.ZipFile(zip_path, 'r') as z:
            z.extractall(XRAY_DIR)
        os.chmod(f"{XRAY_DIR}/xray", 0o755)
        print("Xray-core ready.")

def start_xray():
    setup_xray()
    process = subprocess.Popen(
        [f"{XRAY_DIR}/xray", "run", "-c", CONFIG_PATH],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    print(f"Xray started with PID {process.pid}")
    return process

async def handle(request):
    return web.Response(text="OK", content_type="text/html")

async def websocket_handler(request):
    ws_client = web.WebSocketResponse()
    await ws_client.prepare(request)

    ws_server = await aiohttp.ClientSession().ws_connect(
        f"ws://127.0.0.1:{XRAY_PORT}/vpn-path"
    )

    async def forward_client_to_server():
        try:
            async for msg in ws_client:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    await ws_server.send_str(msg.data)
                elif msg.type == aiohttp.WSMsgType.BINARY:
                    await ws_server.send_bytes(msg.data)
                elif msg.type == aiohttp.WSMsgType.ERROR:
                    break
        except Exception as e:
            print(f"client->server error: {e}")
        finally:
            await ws_server.close()

    async def forward_server_to_client():
        try:
            async for msg in ws_server:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    await ws_client.send_str(msg.data)
                elif msg.type == aiohttp.WSMsgType.BINARY:
                    await ws_client.send_bytes(msg.data)
                elif msg.type == aiohttp.WSMsgType.ERROR:
                    break
        except Exception as e:
            print(f"server->client error: {e}")
        finally:
            await ws_client.close()

    await asyncio.gather(
        forward_client_to_server(),
        forward_server_to_client()
    )

    return ws_client

def main():
    start_xray()
    app = web.Application()
    app.router.add_get('/', handle)
    app.router.add_get('/vpn-path', websocket_handler)
    port = int(os.environ.get("PORT", "8080"))
    print(f"Public server listening on {port}")
    web.run_app(app, host='0.0.0.0', port=port)

if __name__ == "__main__":
    main()
