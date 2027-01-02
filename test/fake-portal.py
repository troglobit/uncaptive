#!/usr/bin/env python3
# SPDX-License-Identifier: ISC
"""Fake Icomera, Oxyfi, Aruba Central and Smart WiFi portals; runs uncaptive against them."""
import importlib.machinery, importlib.util, json, os, socket, subprocess, sys, threading, types, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "uncaptive")


# Aruba Central: trimmed from a real login page, identifiers replaced
ARUBA_PATH = "/portal/scope.cust-0123/GUEST/"
ARUBA_CAPTURE = ".eJw1-capture_x.y"
ARUBA_AP = {"username": "guest&1", "password": "p+w\"d", "method": "POST",
            "continue_url": "http://example.com/?a=1&b=2"}


def aruba_page(network_login, **page):
    cfg = {"page": dict({"action": "login", "allow_anonymous": True,
                         "anonymous_password_required": False,
                         "require_accept_terms": True,
                         "require_sponsor_approval": False,
                         "terms_message": "<p>Terms; {really}</p>",
                         "csrf_token": "csrf-1"}, **page),
           "login": {"capture": ARUBA_CAPTURE, "signed_out": None, "errors": {}},
           "network_login": network_login}
    return ("<html><script>\nvar portal_login_page_config = %s;\n</script>"
            "<div id=\"app\"></div></html>" % json.dumps(cfg).replace("&", "\\u0026"))


# Smart WiFi: trimmed from a real login page, identifiers replaced.  The page
# with the form was not captured, it is made up from what the script expects.
SMART_QUERY = "nasid=1&hardware=fortinet&post=BASE/fgtauth&magic=0123abcd&ssid=Free WiFi&apname=AP4"
SMART_PAGES = {
    "smartwifi": """<html><body class="language-sk"><div class="sw-page loginClickAndGo">
        <div class="sw-button sw-click-and-go sw-custom material-shadow"><p>Pripojte sa</p></div>
        <input id="eula-checkbox" type="checkbox"/></div></body></html>""",
    "smartwifi-back": """<html><div class="sw-page sw-welcome-back"><div class="sw-wifi-loader"></div>
        <input id="eula-checkbox" type="checkbox" checked/></div></html>""",
    "smartwifi-form": """<html><div class="sw-page" id="formPage"><form><input name="email"></form></div></html>""",
}
SMART_PAGES["smartwifi-refused"] = SMART_PAGES["smartwifi"]
SMART_FORM = """<html><form name="search"><input name="q"></form><div class="sw-redirect-page">
    <form name="fortinet-form" method="POST" action="BASE/fgtauth"><input type="hidden" name="magic" value="0123abcd">
    <input type="hidden" name="username" value="guest&amp;1"><input type="hidden" name="password" value="p+w">
    <input type="submit" name="go" value="Go"></form></div></html>"""


class Portal(BaseHTTPRequestHandler):
    mode = "icomera"
    authed = False
    log_lines = []

    def log_message(self, fmt, *a):
        Portal.log_lines.append(fmt % a)

    def send(self, code, body="", ctype="text/html", loc=None, cookie=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if loc:
            self.send_header("Location", loc)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body.encode())

    def jsonp(self, obj):
        self.send(200, "cb(%s);" % json.dumps(obj), "application/javascript")

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        base = "http://%s" % self.headers["Host"]
        if u.path == "/probe":
            if Portal.authed:
                return self.send(204)
            if Portal.mode.startswith("aruba"):
                return self.send(302, loc=base + ARUBA_PATH + "capture?cmd=login&mac=02%3A00%3A00%3A00%3A00%3A01"
                                                             "&url=" + urllib.parse.quote(base + "/probe", ""))
            if Portal.mode.startswith("smartwifi"):
                return self.send(200, '<html><body><script language="JavaScript">window.location="%s/fgtauth?0123abcd";'
                                      '</script></body></html>' % base)
            if Portal.mode == "icomera":
                return self.send(302, loc=base + "/portal/?url=" + urllib.parse.quote(base + "/probe"))
            return self.send(302, loc=base + "/oxyfi/?pushedFrom=" + urllib.parse.quote(base + "/probe"))
        # --- Icomera ---
        if u.path == "/api/jsonp/user/":
            if not Portal.authed:
                return self.send(403)
            return self.jsonp({"authenticated": "1", "ip": "10.1.1.2"})
        if u.path == "/hotspot/hotspot.cgi":
            assert q.get("method") == "login" and q.get("url") and q.get("onerror"), q
            Portal.authed = True
            return self.send(302, loc=q["url"] + "&status=0")
        # --- Oxyfi ---
        if u.path == "/oxyfi/":
            return self.send(200, "<html><script>var beUrl = 'x';var nodeUrl = 'y';"
                                  "var portalName = 'tib';</script></html>")
        if u.path == "/node/nodeCmd":
            rt = q.get("RequestType")
            if rt == "400201":
                return self.jsonp({"Result": 1000, "Data": "D" * 170, "NodeId": "node-1"})
            if rt == "400005":
                if q.get("Data") == "login-token":
                    Portal.authed = True
                    return self.jsonp({"Result": 1000, "Used": 0, "VoucherId": 7})
                return self.jsonp({"Result": 3000, "Used": 0, "VoucherId": 0})
            return self.jsonp({"Error": True})
        if u.path == "/be/beCmd.php":
            p = json.loads(q["params"])
            ev = p["Event"]
            assert p.get("ClientId") and p.get("ClientTime"), p
            Portal.log_lines.append("BE event %s state=%s" % (ev, p.get("State")))
            if ev == "getConfiguration":
                assert p.get("operator") == "tib", p
                return self.jsonp({"ClientData": "cd-1"})
            assert p.get("ClientData") == "cd-1", p
            if ev == "initiate":
                assert p.get("NodeId") == "node-1" and len(p.get("InitiateData", "")) == 170, p
                return self.jsonp({"State": "A6"})
            if ev == "acceptTerms":
                assert p["State"] == "A6"
                return self.jsonp({"State": "A5"})
            if ev == "setupRequest":
                assert p["State"] == "A5"
                return self.jsonp({"State": "S1", "QueueAction": "OX:400005", "Data": "login-token"})
            if ev == "setState":
                return self.jsonp({})
            return self.jsonp({"State": "I1"})
        # --- Aruba Central ---
        if u.path == ARUBA_PATH + "capture":
            # answers 200 and redirects in the page
            url = base + ARUBA_PATH + "login?capture=" + ARUBA_CAPTURE
            return self.send(200, '<HTML><HEAD><TITLE>Loading...</TITLE>'
                                  '<SCRIPT>window.top.location.href = "%s";</SCRIPT>'
                                  '<META HTTP-EQUIV="Refresh" CONTENT="0; URL=%s"></HEAD></HTML>'
                                  % (url, url))
        if u.path == ARUBA_PATH + "login":
            return self.send(200, aruba_page(False, anonymous_password_required=Portal.mode == "aruba-password"),
                             cookie="session=s1; HttpOnly; Path=/")
        if u.path == ARUBA_PATH + "network-login":
            assert self.headers.get("Cookie") == "session=s1", self.headers
            return self.send(200, aruba_page(dict(ARUBA_AP, action=base + "/cgi-bin/login")))
        # --- Smart WiFi ---
        if u.path == "/fgtauth":
            return self.send(200, '<html><body><script language="JavaScript">window.location="%s/smart?%s";'
                                  '</script></body></html>' % (base, SMART_QUERY.replace("BASE", base)))
        if u.path == "/smart":
            assert q["ssid"] == "Free WiFi" and q["apname"] == "AP4", q
            return self.send(302, loc="/portal/1", cookie="smartwifisession=s1; Path=/")
        if u.path in ("/portal/1", "/redirect"):
            assert self.headers.get("Cookie") == "smartwifisession=s1", self.headers
            page = SMART_FORM if u.path == "/redirect" else SMART_PAGES[Portal.mode]
            return self.send(200, page.replace("BASE", base))
        self.send(404, "nope")

    def do_POST(self):
        u = urllib.parse.urlsplit(self.path)
        base = "http://%s" % self.headers["Host"]
        form = dict(urllib.parse.parse_qsl(self.rfile.read(int(self.headers["Content-Length"])).decode()))
        Portal.log_lines.append("POST %s %s" % (u.path, form))
        if u.path == ARUBA_PATH + "login":
            assert not u.query, u.query     # action is relative, drops the query
            assert self.headers.get("Cookie") == "session=s1", self.headers
            assert self.headers.get("Referer", "").startswith(base + ARUBA_PATH + "login?capture="), self.headers
            assert form == {"csrf_token": "csrf-1", "capture": ARUBA_CAPTURE, "accept_terms": "on"}, form
            return self.send(302, loc=base + ARUBA_PATH + "network-login")
        if u.path == "/cgi-bin/login":
            assert form == {"user": ARUBA_AP["username"], "password": ARUBA_AP["password"],
                            "cmd": "authenticate", "Login": "Log In",
                            "url": ARUBA_AP["continue_url"]}, form
            if Portal.mode == "aruba-refused":
                return self.send(302, loc=base + ARUBA_PATH + "login?errmsg=Authentication%20failed")
            Portal.authed = True
            return self.send(302, loc=ARUBA_AP["continue_url"])
        if u.path == "/connection":
            assert self.headers.get("Cookie") == "smartwifisession=s1", self.headers
            assert form == ({"agreement": "true", "connection": "welcomeback"} if Portal.mode == "smartwifi-back" else
                            {"agreement": "true", "connection": "clickandgo", "critizrAgreement": "false"}), form
            return self.send(200, json.dumps({"url": "/redirect"}), "application/json")
        if u.path == "/fgtauth":
            assert form == {"magic": "0123abcd", "username": "guest&1", "password": "p+w"}, form
            Portal.authed = Portal.mode != "smartwifi-refused"
            return self.send(302, loc="http://example.com/")
        self.send(404, "nope")


def run(mode, extra=()):
    Portal.mode, Portal.authed, Portal.log_lines = mode, False, []
    srv = HTTPServer(("127.0.0.1", 0), Portal)
    t = threading.Thread(target=srv.serve_forever, daemon=True); t.start()
    base = "http://127.0.0.1:%d" % srv.server_port
    cmd = [sys.executable, TOOL, "-v", "--retries", "1", "--probe", base + "/probe",
           "--base", base, "--handler", mode.split("-")[0]] + list(extra)
    r = subprocess.run(cmd, capture_output=True, text=True)
    srv.shutdown()
    return r, Portal.authed


def check_dns():
    """A temporary failure to resolve a name is tried again, others are not."""
    loader = importlib.machinery.SourceFileLoader("uncaptive", TOOL)
    tool = importlib.util.module_from_spec(importlib.util.spec_from_loader("uncaptive", loader))
    sys.dont_write_bytecode = True
    loader.exec_module(tool)
    tool.time = types.SimpleNamespace(sleep=lambda s: None)
    Portal.authed = True
    srv = HTTPServer(("127.0.0.1", 0), Portal)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://portal.test:%d/probe" % srv.server_port
    resolve, fails = socket.getaddrinfo, 0
    for name, err, errors, tries, status, calls in (
            ("flaky", socket.EAI_AGAIN, 2, 3, 204, 3),
            ("down", socket.EAI_AGAIN, 9, 3, None, 3),
            ("once", socket.EAI_AGAIN, 9, 1, None, 1),
            ("unknown", socket.EAI_NONAME, 9, 3, None, 1)):
        seen = []

        def flaky(host, *a, **kw):
            seen.append(host)
            if len(seen) <= errors:
                raise socket.gaierror(err, "test")
            return resolve("127.0.0.1", *a, **kw)
        socket.getaddrinfo = flaky
        try:
            got = tool.fetch(url, tries=tries)[0]
        finally:
            socket.getaddrinfo = resolve
        ok = got == status and len(seen) == calls
        print("dns %-8s status=%s lookups=%d %s" % (name, got, len(seen), "PASS" if ok else "FAIL"))
        fails += not ok
    srv.shutdown()
    return fails


def main():
    fails = check_dns()
    for mode in ("icomera", "oxyfi", "aruba", "smartwifi", "smartwifi-back"):
        r, authed = run(mode)
        ok = r.returncode == 0 and authed
        print("%-8s rc=%d authed=%s %s" % (mode, r.returncode, authed, "PASS" if ok else "FAIL"))
        if not ok or "-v" in sys.argv:
            print(r.stderr); print("\n".join(Portal.log_lines))
        fails += not ok
    # not click-through, or refused by the access point: must report failure
    for mode, msg in (("aruba-password", "anonymous_password_required"),
                      ("aruba-refused", "access point refused"),
                      ("smartwifi-form", "not click-through"),
                      ("smartwifi-refused", "still offline")):
        r, authed = run(mode)
        ok = r.returncode == 1 and not authed and msg in r.stderr
        print("%-8s rc=%d authed=%s %s" % (mode, r.returncode, authed, "PASS" if ok else "FAIL"))
        if not ok or "-v" in sys.argv:
            print(r.stderr); print("\n".join(Portal.log_lines))
        fails += not ok
    # already online: must not touch anything and exit 0
    Portal.authed = True
    srv = HTTPServer(("127.0.0.1", 0), Portal)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    r = subprocess.run([sys.executable, TOOL, "--retries", "1",
                        "--probe", "http://127.0.0.1:%d/probe" % srv.server_port],
                       capture_output=True, text=True)
    srv.shutdown()
    ok = r.returncode == 0 and "no captive portal" in r.stderr
    print("%-8s rc=%d %s" % ("online", r.returncode, "PASS" if ok else "FAIL")); fails += not ok
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
