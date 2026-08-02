import json
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from cortex.config import load_config
from cortex.agent import CortexAgent
from cortex.ui.display import console, play_sound

class GatewayHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Suppress standard HTTP logs
        return

    def do_POST(self):
        if self.path == "/api/agent/run":
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length).decode('utf-8')
            
            try:
                data = json.loads(post_data)
                prompt = data.get("prompt", "")
                
                if not prompt:
                    self.send_response(400)
                    self.end_headers()
                    self.wfile.write(b'{"error": "Prompt parameter missing"}')
                    return

                # Execute task via Cortex Agent
                config = load_config()
                agent = CortexAgent(config, auto_approve=True)
                output = agent.run_query(prompt)

                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                response = json.dumps({"status": "success", "output": output})
                self.wfile.write(response.encode('utf-8'))
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                err_resp = json.dumps({"error": str(e)})
                self.wfile.write(err_resp.encode('utf-8'))
        else:
            self.send_response(404)
            self.end_headers()

class GatewayServer:
    def __init__(self, port: int = 8900):
        self.port = port
        self.server = None
        self.thread = None

    def start(self):
        self.server = HTTPServer(('0.0.0.0', self.port), GatewayHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        console.print(f"\n[bold green]🌐 Cortex Gateway Daemon listening on http://localhost:{self.port}/api/agent/run[/bold green]")
        play_sound("success")

gateway_server = GatewayServer()
