"""Disposable fixture: browser form renders one of two synthetic states."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import os


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/control":
            body = "<h1 id='health'>not ready</h1>" if os.environ.get("LAB_MODE") == "bad-control" else "<h1 id='health'>lab ready</h1>"
        elif self.path == "/form" and os.environ.get("LAB_MODE") == "redirect":
            self.send_response(302)
            self.send_header("Location", "/outside")
            self.end_headers()
            return
        elif self.path == "/outside":
            print("OUTSIDE_REACHED", flush=True)
            self.send_error(404)
            return
        elif self.path == "/form":
            state = "fixed-state" if os.environ.get("LAB_MODE") == "candidate" else "vulnerable-state"
            extra = "fetch('/outside').catch(() => {});" if os.environ.get("LAB_MODE") == "offscope" else ""
            body = f"""<!doctype html><form onsubmit="event.preventDefault();
              {extra} document.querySelector('#result').textContent='{state}:' + document.querySelector('#address').value;">
              <label>Address <input id='address'></label><button id='submit'>Review</button></form>
              <p id='result'></p>"""
        else:
            self.send_error(404)
            return
        encoded = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, *_args):
        pass


HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
