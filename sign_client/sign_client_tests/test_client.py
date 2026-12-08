import asyncio
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest.mock import patch

import pytest

from sign_client.client import SignClient
from sign_client.error import AssertionException
from sign_client.model import UserStateInfo


@pytest.fixture
def http_client():
    received = []

    class Handler(BaseHTTPRequestHandler):
        def respond(self):
            body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
            received.append((self.command, self.path, self.headers, body))
            if self.path == '/error':
                status, response = 400, {'code': 'INVALID_REQUEST', 'message': 'Bad request'}
            else:
                status, response = 200, {'userId': 'user-1'}
            data = b'' if self.command == 'PUT' else json.dumps(response).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = respond
        do_PUT = respond

        def log_message(self, *args):
            pass

    server = HTTPServer(('127.0.0.1', 0), Handler)
    thread = Thread(target=server.serve_forever)
    thread.start()
    loop = asyncio.new_event_loop()
    try:
        with patch('sign_client.client.asyncio.get_event_loop', return_value=loop):
            client = SignClient({}, 'example.invalid', 'test-key', 'admin@example.invalid')
        client.api_url = f'http://127.0.0.1:{server.server_port}/'
        yield client, received
    finally:
        loop.close()
        server.shutdown()
        thread.join()
        server.server_close()


@pytest.mark.parametrize('method, expected', [
    ('GET', {'userId': 'user-1'}),
    ('PUT', ''),
])
def test_async_http_response(http_client, method, expected):
    client, received = http_client
    result, status = client.call_with_retry_sync(
        method, client.api_url + 'users/user-1', client.header_json())
    assert (result, status) == (expected, 200)
    assert received[0][0] == method
    assert received[0][2]['Authorization'] == 'Bearer test-key'


def test_async_http_error(http_client):
    client, _ = http_client
    with pytest.raises(AssertionException, match='400 INVALID_REQUEST Bad request'):
        client.call_with_retry_sync('GET', client.api_url + 'error', client.header_json())


def test_sync_user_state_update(http_client):
    client, received = http_client
    client.update_user_state('user-1', UserStateInfo(state='INACTIVE'))
    method, path, headers, body = received[0]
    assert (method, path) == ('PUT', '/users/user-1/state')
    assert headers['Authorization'] == 'Bearer test-key'
    assert json.loads(body)['state'] == 'INACTIVE'
