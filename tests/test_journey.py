"""Exercise a local browser, an HTTP boundary and the SQLite example together."""
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest

from examples.overtime.server.payments import initialize, record

PAGE = """<!doctype html><html lang="en"><title>Payment history</title>
<main><h1>Payment history</h1><p>Payments recorded: COUNT</p>
<button>Record payment</button><output></output></main>
<script>
document.querySelector("button").onclick = async () => {
  const response = await fetch("/payments", {method: "POST"})
  document.querySelector("output").textContent = await response.text()
}
</script></html>"""


class PaymentHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        return

    def reply(self, code, content, kind="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(content.encode())

    def do_GET(self):
        if self.path != "/":
            return self.reply(404, "Missing")
        with closing(sqlite3.connect(self.server.database)) as db:
            count, = db.execute("SELECT count(*) FROM payments WHERE tenant='A'").fetchone()
        self.reply(200, PAGE.replace("COUNT", str(count)), "text/html")

    def do_POST(self):
        if self.path != "/payments":
            return self.reply(404, "Missing")
        with closing(sqlite3.connect(self.server.database)) as db:
            try:
                created = record(db, "A", self.server.role, 1)
            except PermissionError:
                return self.reply(403, "Denied")
        self.reply(201 if created else 200, "Recorded" if created else "Already recorded")


class Journey(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("SWARM_GATE") or os.environ.get("SWARM_CHROMIUM"), "run the browser gate")
    def test_payment(self):
        from playwright.sync_api import sync_playwright, expect
        with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), PaymentHandler) as server:
            server.database = Path(temp) / "test.db"
            with closing(sqlite3.connect(server.database)) as db, db:
                initialize(db)
                db.execute("INSERT INTO shifts VALUES ('A', 1, 'Approved')")
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with sync_playwright() as driver:
                    browser = driver.chromium.launch(executable_path=os.environ.get("SWARM_CHROMIUM"))
                    page = browser.new_page(viewport={"width": 375, "height": 700})
                    page.goto(f"http://127.0.0.1:{server.server_port}/")
                    for role, status, message, count in [("employee", 403, "Denied", 0),
                                                          ("payroll", 201, "Recorded", 1),
                                                          ("payroll", 200, "Already recorded", 1)]:
                        server.role = role
                        page.keyboard.press("Tab")
                        expect(page.get_by_role("button")).to_be_focused()
                        with page.expect_response("**/payments") as response:
                            page.keyboard.press("Enter")
                        self.assertEqual(response.value.status, status)
                        expect(page.locator("output")).to_have_text(message)
                        if os.environ.get("SWARM_TOOLS"):
                            page.add_script_tag(path="tools/node_modules/axe-core/axe.min.js")
                            self.assertEqual(page.evaluate("async () => (await axe.run()).violations.map(v => v.id)"), [])
                        page.reload()
                        expect(page.locator("p")).to_have_text(f"Payments recorded: {count}")
                    browser.close()
            finally:
                server.shutdown()
                thread.join()
