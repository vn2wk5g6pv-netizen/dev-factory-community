"""Use real HTTP locally and scripted responses. No external accounts."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest import TestCase

from dfcommunity.model import Model


class TransportTest(TestCase):
    def test_local_compatible_endpoint_and_redirect(self):
        seen = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                seen.append((self.path, self.headers['Authorization'], body['model']))
                if len(seen) == 2:
                    self.send_response(302)
                    self.send_header('Location', '/elsewhere')
                    self.end_headers()
                    return
                decision = json.dumps({'approved':True,'reason':'matches the contract'})
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({'choices':[{'message':{'content':decision}}]}).encode())
        with HTTPServer(('127.0.0.1', 0), Handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                client = Model(f'http://127.0.0.1:{server.server_port}/v1', 'fixture', 'writer','reader')
                self.assertEqual(client.review('task','diff'), (True, 'matches the contract'))
                with self.assertRaisesRegex(ValueError,'redirect'):
                    client.review('task','diff')
                self.assertEqual(seen, [('/v1/chat/completions','Bearer fixture','reader')] * 2)
            finally:
                server.shutdown()
                thread.join()
