import asyncio
import json
import threading
import time
from pathlib import Path

try:
    from websockets.asyncio.client import connect
    from websockets.asyncio.server import serve as ws_serve
except ImportError:
    from websockets.client import connect
    from websockets.server import serve as ws_serve

SCHEMA = "deadlock-classic.udp-relay/1"


def stamp():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _append(path, row):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = dict(row)
    row.setdefault("at", stamp())
    row["schema"] = SCHEMA
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return row


def _thread(target):
    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    return thread


def serve(port=8798, game_host="127.0.0.1", game_port=27115, host="127.0.0.1",
          out="artifacts/session"):
    log = Path(out) / "relay-server.jsonl"

    async def handler(websocket):
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()

        class GameUdp(asyncio.DatagramProtocol):
            def datagram_received(self, data, addr):
                loop.call_soon_threadsafe(queue.put_nowait, data)

        transport, _ = await loop.create_datagram_endpoint(
            GameUdp, remote_addr=(str(game_host), int(game_port)))
        peer = str(websocket.remote_address)
        _append(log, {"kind": "relay.connected", "peer": peer})
        received = 0
        sent = 0

        async def udp_to_ws():
            nonlocal sent
            while True:
                data = await queue.get()
                await websocket.send(data)
                sent += len(data)

        async def ws_to_udp():
            nonlocal received
            async for message in websocket:
                if isinstance(message, bytes):
                    transport.sendto(message)
                    received += len(message)

        try:
            await asyncio.gather(udp_to_ws(), ws_to_udp())
        except Exception as error:
            _append(log, {"kind": "relay.error", "peer": peer, "detail": str(error)[:300]})
        finally:
            transport.close()
            _append(log, {"kind": "relay.disconnected", "peer": peer,
                          "bytes_from_game": sent, "bytes_to_game": received})

    async def run():
        await ws_serve(handler, str(host), int(port))
        await asyncio.Future()

    _thread(lambda: asyncio.run(run()))
    return {"ok": True, "schema": SCHEMA, "host": host, "port": int(port),
            "game": f"{game_host}:{int(game_port)}", "log": str(log)}


def client(tunnel_url, listen_host="127.0.0.1", listen_port=27116, out="artifacts/session"):
    url = str(tunnel_url)
    if url.startswith("https://"):
        url = "wss://" + url[len("https://"):]
    elif url.startswith("http://"):
        url = "ws://" + url[len("http://"):]
    log = Path(out) / "relay-client.jsonl"

    async def run():
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()
        clients = {}

        class PlayerUdp(asyncio.DatagramProtocol):
            def datagram_received(self, data, addr):
                clients["addr"] = addr
                loop.call_soon_threadsafe(queue.put_nowait, data)

        transport, _ = await loop.create_datagram_endpoint(
            PlayerUdp, local_addr=(str(listen_host), int(listen_port)))
        _append(log, {"kind": "relay.client-connected", "url": url,
                      "listen": f"{listen_host}:{int(listen_port)}"})
        received = 0
        sent = 0
        async with connect(url, max_size=None) as websocket:
            async def ws_to_udp():
                nonlocal sent
                async for message in websocket:
                    if isinstance(message, bytes) and clients.get("addr"):
                        transport.sendto(message, clients["addr"])
                        sent += len(message)

            async def udp_to_ws():
                nonlocal received
                while True:
                    data = await queue.get()
                    await websocket.send(data)
                    received += len(data)

            try:
                await asyncio.gather(ws_to_udp(), udp_to_ws())
            finally:
                _append(log, {"kind": "relay.client-disconnected", "url": url,
                              "bytes_from_game": received, "bytes_to_game": sent})

    _thread(lambda: asyncio.run(run()))
    return {"ok": True, "schema": SCHEMA, "url": url,
            "listen": f"{listen_host}:{int(listen_port)}", "log": str(log)}
