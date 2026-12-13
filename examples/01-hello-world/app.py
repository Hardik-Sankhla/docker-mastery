#!/usr/bin/env python3
"""Simple HTTP server for demonstration."""

import os
from http.server import HTTPServer, BaseHTTPRequestHandler

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        hostname = os.uname().nodename
        message = f"""
        <html>
        <body>
            <h1>Hello from Docker! 🐳</h1>
            <p>Hostname: {hostname}</p>
            <p>Python: {os.sys.version}</p>
        </body>
        </html>
        """
        self.wfile.write(message.encode())

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    server = HTTPServer(('0.0.0.0', port), Handler)
    print(f"Starting server on port {port}...")
    server.serve_forever()