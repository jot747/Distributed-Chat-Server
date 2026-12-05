"""
Multithreaded HTTP server for the browser chat client.

Serves webclient.html and a small REST API, and forwards messages to the
chat server (chat_server.py) over TCP. Each request runs in its own thread.

Endpoints
  GET    /                    -> webclient.html
  GET    /files/<path>        -> static file from server/files/
  POST   /api/login/<name>    -> sets a "username" session cookie
  DELETE /api/login           -> clears the session cookie
  GET    /api/messages        -> full chat history (requires cookie)
  POST   /api/messages        -> send {"message": "..."} (requires cookie)
"""

import json
import mimetypes
import os
import socket
import threading
from time import gmtime, strftime

HOST = ""                 # All available interfaces
PORT = 8000

CHAT_SERVER = ("127.0.0.1", 50009)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CLIENT_PAGE = os.path.join(BASE_DIR, "webclient.html")
FILES_DIR = os.path.join(BASE_DIR, "files")


def http_response(status, body, content_type="text/html", extra_headers=""):
    """Build a complete HTTP/1.1 response as bytes."""
    if isinstance(body, str):
        body = body.encode()
    head = (
        f"HTTP/1.1 {status}\r\n"
        f"Content-Type: {content_type}\r\n"
        f"{extra_headers}"
        f"Content-Length: {len(body)}\r\n\r\n"
    )
    return head.encode() + body


def read_cookies(request):
    """Return the request's cookies as a dict."""
    cookies = {}
    for line in request.split("\r\n"):
        if line.lower().startswith("cookie:"):
            for cookie in line.split(":", 1)[1].split(";"):
                if "=" in cookie:
                    key, value = cookie.strip().split("=", 1)
                    cookies[key] = value
    return cookies


def read_message(request):
    """Extract the "message" field from a JSON request body."""
    body = request.split("\r\n\r\n", 1)[-1]
    return json.loads(body)["message"]


def get_all_messages():
    """Ask the chat server for the full message history."""
    with socket.create_connection(CHAT_SERVER) as server:
        server.sendall(b"GET ALL")
        chunks = []
        while True:
            chunk = server.recv(1024)
            if not chunk:
                break
            chunks.append(chunk)
    return b"".join(chunks).decode()


def send_to_chat_server(message):
    """Forward a message to the chat server, which stores and relays it."""
    with socket.create_connection(CHAT_SERVER) as server:
        server.sendall(("POST " + message).encode())
        # The chat server closes the connection once the message is stored.
        while server.recv(1024):
            pass


def serve_file(conn, url_path):
    """Serve a file from FILES_DIR, refusing paths that escape it."""
    relative = url_path[len("/files/"):]
    full_path = os.path.realpath(os.path.join(FILES_DIR, relative))

    if not full_path.startswith(os.path.realpath(FILES_DIR) + os.sep) or not os.path.isfile(full_path):
        conn.sendall(http_response("404 Not Found", "404 Not Found"))
        return

    content_type = mimetypes.guess_type(full_path)[0] or "application/octet-stream"
    with open(full_path, "rb") as f:
        conn.sendall(http_response("200 OK", f.read(), content_type))


def handle_request(conn, addr):
    with conn:
        request = conn.recv(1024).decode()
        if not request:
            return

        parts = request.split(" ")
        method, path = parts[0], parts[1] if len(parts) > 1 else "/"
        username = read_cookies(request).get("username")

        if method == "GET" and path == "/":
            with open(CLIENT_PAGE) as f:
                conn.sendall(http_response("200 OK", f.read()))

        elif method == "GET" and path.startswith("/files/"):
            serve_file(conn, path)

        elif method == "POST" and path.startswith("/api/login/"):
            name = path[len("/api/login/"):]
            conn.sendall(http_response(
                "200 OK",
                f"\nWelcome, {name}!",
                extra_headers=f"Set-Cookie: username={name}; Path=/; HttpOnly\r\n",
            ))

        elif method == "DELETE" and path.startswith("/api/login"):
            conn.sendall(http_response(
                "200 OK",
                "\nGoodbye!",
                extra_headers="Set-Cookie: username=; Path=/; HttpOnly; "
                              "Expires=Thu, 01 Jan 1970 00:00:00 GMT\r\n",
            ))

        elif method == "POST" and path == "/api/messages":
            if not username:
                conn.sendall(http_response("403 Forbidden", "403 Forbidden"))
                return
            try:
                msg = read_message(request)
            except (ValueError, KeyError):
                conn.sendall(http_response("400 Bad Request", "400 Bad Request"))
                return

            time_now = strftime("%Y-%m-%d %H:%M:%S", gmtime())
            send_to_chat_server(f"{username} {time_now}: {msg}\n")
            conn.sendall(http_response("200 OK", "Message Sent"))

        elif method == "GET" and path == "/api/messages":
            if not username:
                conn.sendall(http_response("403 Forbidden", "Forbidden"))
                return
            conn.sendall(http_response("200 OK", get_all_messages()))

        else:
            conn.sendall(http_response("404 Not Found", "404 Not Found"))


def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen()
        print(f"Web server listening on http://localhost:{PORT}")

        while True:
            conn, addr = s.accept()
            threading.Thread(target=handle_request, args=(conn, addr), daemon=True).start()


if __name__ == "__main__":
    main()
