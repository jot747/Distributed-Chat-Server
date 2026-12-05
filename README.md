# Distributed Chat Server

A real-time chat system written from scratch in Python with raw sockets. No web framework is used. Browser users and terminal users share one chat room. Messages are relayed live and saved to disk, so the history survives a restart.

![Web client screenshot](docs/screenshot.png)

## How it works

```
 Browser (frontend/)                              Terminal clients
        │  HTTP + cookies                                │  TCP :50008
        ▼                                                ▼
 ┌──────────────────────┐   TCP :50009   ┌──────────────────────────┐
 │  web_server.py       │ ─────────────► │  chat_server.py          │
 │  multithreaded HTTP  │                │  select() event loop     │──► data/msgs.txt
 │  REST API on :8000   │ ◄───────────── │  stores + relays msgs    │
 └──────────────────────┘                └──────────────────────────┘
```

- **`backend/chat_server.py`** is the core of the system. A single `select()` loop watches every socket at once, with no threads. Terminal clients keep a persistent connection. New clients receive the last 20 messages when they join, and every new message is broadcast to everyone connected.
- **`backend/web_server.py`** is a hand-written HTTP/1.1 server that handles each request on its own thread. It serves the browser client from `frontend/`, tracks users with a cookie-based session, and passes messages to the chat server over TCP.
- **`frontend/`** is the browser UI (`index.html` + `js/app.js`). It logs in, sends messages, and polls `/api/messages` every 2 seconds for new ones.

## Features

- Event-driven TCP server using `select()` to handle many clients at once
- Multithreaded HTTP server built on raw sockets
- Cookie-based login sessions (`HttpOnly` cookie)
- Message history saved to disk and replayed to clients who join
- Input validation for usernames and message format
- Static file serving for the frontend that blocks path-traversal tricks such as `../`

## REST API

| Method   | Endpoint             | Description                                   |
|----------|----------------------|-----------------------------------------------|
| `GET`    | `/`                  | Serves the web client (`frontend/index.html`) |
| `POST`   | `/api/login/<name>`  | Logs in and sets a `username` session cookie  |
| `DELETE` | `/api/login`         | Logs out and clears the cookie                |
| `GET`    | `/api/messages`      | Returns the full chat history (needs login)   |
| `POST`   | `/api/messages`      | Sends `{"message": "..."}` (needs login)      |
| `GET`    | `/<path>`            | Serves other frontend files, e.g. `/js/app.js`|

Requests to `/api/messages` without a session cookie get `403 Forbidden`.

## Running it

Requires Python 3.8+. There are no third-party packages to install.

```sh
# Terminal 1 – start the chat server
python3 backend/chat_server.py

# Terminal 2 – start the web server
python3 backend/web_server.py
```

Then open **http://localhost:8000** in a browser, enter a username and start chatting. Open a second browser window to chat with yourself.

### Terminal protocol

Terminal clients connect to port **50008**. The first line they send is their username, and the server replies with recent history. After that, each message uses this format:

```
<username> <YYYY-MM-DD> <HH:MM:SS>: <message>
```

For example, with netcat:

```sh
nc localhost 50008
Alice
Alice 2024-10-31 06:31:09: Hello from the terminal!
```

## Project structure

```
├── backend/
│   ├── chat_server.py   # TCP chat server (select-based)
│   ├── web_server.py    # Multithreaded HTTP server + REST API
│   └── data/
│       └── msgs.txt     # Persisted chat history (sample messages included)
├── frontend/
│   ├── index.html       # Browser client page
│   └── js/
│       └── app.js       # Login, messaging and 2-second polling
└── docs/
    └── screenshot.png
```

## Tech

Python · TCP/IP sockets · `select` · `threading` · HTTP/1.1 · cookies · HTML · JavaScript
