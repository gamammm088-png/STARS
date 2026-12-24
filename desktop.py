import threading
import time
import webview
from app import app, init_db


def run_server():
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)


if __name__ == "__main__":
    threading.Thread(target=run_server, daemon=True).start()
    time.sleep(1.5)
    webview.create_window("STARS", "http://127.0.0.1:5000", width=1100, height=800)
    webview.start()