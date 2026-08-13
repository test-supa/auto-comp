import asyncio
import json
import logging
from aiohttp import web
import aiohttp
import executor
from node_extractor import get_ui_tree

logging.basicConfig(level=logging.INFO)

async def index(request):
    with open('dashboard.html', 'r') as f:
        return web.Response(text=f.read(), content_type='text/html')

async def websocket_handler(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    
    logging.info("Dashboard connected via WebSocket")
    
    async def send_tree_loop():
        try:
            while True:
                tree_json = get_ui_tree()
                await ws.send_str(json.dumps({"type": "update", "tree": json.loads(tree_json)}))
                await asyncio.sleep(2.0) # Refresh every 2 seconds
        except Exception as e:
            logging.info(f"Tree loop stopped: {e}")

    task = asyncio.create_task(send_tree_loop())
    
    try:
        async for msg in ws:
            if msg.type == aiohttp.WSMsgType.TEXT:
                data = json.loads(msg.data)
                if data.get("action") == "click":
                    node_id = data.get("id")
                    logging.info(f"Dashboard requested click on node {node_id}")
                    # Fetch current tree to find bounds
                    import node_extractor
                    current_tree = json.loads(node_extractor.get_ui_tree())
                    executor.execute_action({"action": "click", "node_id": node_id}, current_tree)
    finally:
        task.cancel()
        logging.info("Dashboard disconnected")
        
    return ws

app = web.Application()
app.add_routes([
    web.get('/', index),
    web.get('/ws', websocket_handler)
])

if __name__ == '__main__':
    web.run_app(app, host='127.0.0.1', port=8080)
