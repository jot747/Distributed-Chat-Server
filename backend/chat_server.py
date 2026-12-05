"""
Chat server.

Listens on two TCP ports:
  * PORT     (50008) - terminal clients keep a persistent connection and
                       exchange messages in the form "<username> <date> <time>: <message>".
  * WEB_PORT (50009) - the web server opens a short-lived connection per request
                       and sends either "GET ALL" or "POST <message>".

A single select() loop serves every socket, so no threads are needed here.
Every message is appended to backend/data/msgs.txt so history survives restarts.
"""

import os
import select
import socket
import sys
import traceback

HOST = ""          # Listen on all interfaces
PORT = 50008       # Terminal clients
WEB_PORT = 50009   # Web server (web_server.py)

HISTORY_SIZE = 20  # Messages replayed to a newly connected terminal client

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MESSAGES_FILE = os.path.join(BASE_DIR, "data", "msgs.txt")

webclients = []
termclients = []


def store_message(content):
    """Append a message to the history file."""
    with open(MESSAGES_FILE, "a") as f:
        f.write(content)


def send_all_messages(conn):
    """Send the whole history to the web server."""
    with open(MESSAGES_FILE, "r") as f:
        conn.sendall(f.read().encode())


def send_prior_messages(conn):
    """Replay the most recent messages to a newly connected terminal client."""
    try:
        with open(MESSAGES_FILE, "r") as f:
            lines = f.readlines()
        for line in lines[-HISTORY_SIZE:]:
            conn.sendall(line.encode())
    except OSError:
        print("No message history yet")

    print("NEW CLIENT")


def relay(data, clients):
    """Store a message and forward it to every connected client."""
    store_message(data.decode())
    for other in clients:
        other.sendall(data)


def handle_web_request(conn, clients):
    """Handle a one-shot request from web_server.py, then close the connection."""
    msg_list = conn.recv(1024).decode().split()

    if not msg_list:
        clients.remove(conn)
        conn.close()
        return

    if msg_list[0] == "POST":
        web_message = " ".join(msg_list[1:]) + "\n"
        store_message(web_message)
        clients.remove(conn)
        conn.close()

        # Push the browser's message to everyone on a terminal
        for other in clients:
            if other in termclients:
                other.sendall(web_message.encode())

    elif msg_list[0] == "GET" and len(msg_list) > 1 and msg_list[1] == "ALL":
        send_all_messages(conn)
        clients.remove(conn)
        conn.close()


def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as term_socket, \
         socket.socket(socket.AF_INET, socket.SOCK_STREAM) as web_socket:

        term_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        web_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        term_socket.bind((HOST, PORT))
        web_socket.bind((HOST, WEB_PORT))

        term_socket.listen()
        web_socket.listen()
        print(f"Chat server listening on {PORT} (terminal) and {WEB_PORT} (web)")

        clients = []  # Every client socket currently being served

        while True:
            try:
                inputs = [term_socket, web_socket] + clients
                readable, _, _ = select.select(inputs, [], inputs)

                for client in readable:

                    if client is web_socket:
                        conn, _ = web_socket.accept()
                        clients.append(conn)
                        webclients.append(conn)
                        handle_web_request(conn, clients)

                    if client is term_socket:
                        conn, addr = term_socket.accept()
                        print("Connected by", addr)
                        clients.append(conn)
                        termclients.append(conn)

                    if client in clients:
                        data = client.recv(1024)
                        msg = data.decode()
                        word_count = len(msg.split())

                        if not data:
                            print("goodbye")
                            clients.remove(client)
                            client.close()
                            continue

                        if client == readable[-1]:
                            # A newly joined client first sends just its username:
                            # reply with the recent history.
                            if word_count == 1:
                                send_prior_messages(client)

                            elif word_count >= 4:      # "<user> <date> <time>: <message>"
                                relay(data, clients)

                            elif word_count == 3:      # Empty message, ignore it
                                print("Invalid Message")

                            else:                      # Invalid username, drop the client
                                client.sendall(b"Invalid Username")
                                clients.remove(client)
                                client.close()
                                print("Invalid Username")

                        else:
                            if word_count >= 4:
                                relay(data, clients)
                            elif word_count == 3:
                                print("Invalid Message")

            except KeyboardInterrupt:
                print("You have quit")
                sys.exit(0)

            except Exception as e:
                print("Unexpected error:", e)
                print("-" * 60)
                traceback.print_exc(file=sys.stdout)
                print("-" * 60)


if __name__ == "__main__":
    main()
