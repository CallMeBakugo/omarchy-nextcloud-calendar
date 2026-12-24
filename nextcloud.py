"""Read Nextcloud Calendar over CalDAV and pair via Nextcloud Login Flow v2."""
import base64
import json
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree as ET

import dbus
from icalendar import Calendar

D = "{DAV:}"
C = "{urn:ietf:params:xml:ns:caldav}"


class CalendarError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def server_url(value):
    if not value:
        raise CalendarError("unconfigured")
    if len(value) > 4096 or any(c.isspace() or ord(c) < 32 or c in "\\?#" for c in value):
        raise CalendarError("invalidServer")
    try:
        parts = urlsplit(value)
        if parts.scheme != "https" or not parts.hostname or parts.username is not None:
            raise ValueError
        _ = parts.port  # Validate the optional port.
    except ValueError:
        raise CalendarError("invalidServer") from None
    return value.rstrip("/")


def endpoint(base, href):
    if not isinstance(href, str) or not href or len(href) > 4096 or any(
        c.isspace() or ord(c) < 32 or c == "\\" for c in href
    ):
        raise CalendarError("serverError")
    url = urljoin(base, href)
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc != urlsplit(base).netloc or parts.fragment:
        raise CalendarError("serverError")
    return url


def open_browser(url):
    # Keep pairing URLs out of process arguments, even if the portal fails.
    dbus.SessionBus().call_blocking(
        "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
        "org.freedesktop.portal.OpenURI", "OpenURI", "ssa{sv}", ("", url, {}), timeout=10,
    )


def request(url, method, body=b"", headers=None, limit=65536):
    req = Request(url, data=body, method=method,
                  headers={"User-Agent": "Omarchy Nextcloud Calendar", **(headers or {})})
    with build_opener(NoRedirect()).open(req, timeout=10) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise CalendarError("limit")
    return data


def secret(server, action, value=None):
    args = ["/usr/bin/secret-tool", action]
    if action == "store":
        args.append("--label=Omarchy Nextcloud Calendar")
    args.extend(["application", "community.nextcloud-calendar", "server", server])
    result = subprocess.run(args, input=value, capture_output=True,
                            timeout=45, text=True)
    if result.returncode:
        if action == "lookup" and not result.stderr.strip():
            raise CalendarError("unpaired")
        raise CalendarError("keyring")
    return result.stdout


def pair(server):
    flow = json.loads(request(server + "/index.php/login/v2", "POST"))
    poll = endpoint(server + "/", flow["poll"]["endpoint"])
    login = endpoint(server + "/", flow["login"])
    token = flow["poll"]["token"]
    if not isinstance(token, str) or not 1 <= len(token) <= 2048:
        raise CalendarError("serverError")
    open_browser(login)
    data = urlencode({"token": token}).encode()
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        time.sleep(3)
        try:
            info = json.loads(request(poll, "POST", data))
        except HTTPError as err:
            if err.code == 404:
                continue
            raise
        if server_url(info["server"]) != server:
            raise CalendarError("invalidServer")
        credentials = [info["loginName"], info["appPassword"]]
        if not all(isinstance(x, str) and 0 < len(x) <= 1024 for x in credentials):
            raise CalendarError("serverError")
        secret(server, "store", json.dumps(credentials))
        return {"status": "ok"}
    raise CalendarError("expired")


class Dav:
    def __init__(self, server, username, password):
        self.server = server
        value = base64.b64encode(f"{username}:{password}".encode()).decode()
        self.headers = {"Authorization": "Basic " + value, "Content-Type": "application/xml; charset=utf-8"}
        self.bytes_left = 16 * 1024 * 1024

    def query(self, url, method, depth, body):
        raw = request(url, method, body.encode(), {**self.headers, "Depth": str(depth)},
                      limit=min(self.bytes_left, 4 * 1024 * 1024))
        self.bytes_left -= len(raw)
        root = ET.fromstring(raw)
        if root.tag != D + "multistatus":
            raise CalendarError("serverError")
        for item in root.findall(D + "response"):
            path = item.findtext(D + "href")
            for stat in item.findall(D + "propstat"):
                if stat.findtext(D + "status", "").split()[1:2] == ["200"]:
                    yield endpoint(url, path), stat.find(D + "prop")

    def props(self, url, depth, names):
        body = f'<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav"><d:prop>{names}</d:prop></d:propfind>'
        return self.query(url, "PROPFIND", depth, body)

    def linked(self, url, name, tag):
        for _, props in self.props(url, 0, name):
            href = props.findtext(tag + "/" + D + "href")
            if href:
                return endpoint(url, href)
        raise CalendarError("serverError")

    def calendars(self):
        principal = self.linked(self.server + "/remote.php/dav/", "<d:current-user-principal/>",
                                D + "current-user-principal")
        home = self.linked(principal, "<c:calendar-home-set/>", C + "calendar-home-set")
        names = "<d:resourcetype/><d:displayname/><c:supported-calendar-component-set/>"
        calendars = {}
        for path, props in self.props(home, 1, names):
            kind = props.find(D + "resourcetype")
            if kind is None or kind.find(C + "calendar") is None:
                continue
            supported = props.find(C + "supported-calendar-component-set")
            if supported is not None and not any(c.get("name") == "VEVENT" for c in supported):
                continue
            calendars[path] = clean(props.findtext(D + "displayname", ""))
            if len(calendars) > 128:
                raise CalendarError("limit")
        return calendars

    def objects(self, path, start, stop):
        bounds = f'start="{start:%Y%m%d}T000000Z" end="{stop:%Y%m%d}T000000Z"'
        query = f'''<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">
          <d:prop><c:calendar-data><c:expand {bounds}/></c:calendar-data></d:prop>
          <c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT">
          <c:time-range {bounds}/></c:comp-filter></c:comp-filter></c:filter></c:calendar-query>'''
        for _, props in self.query(path, "REPORT", 1, query):
            data = props.findtext(C + "calendar-data")
            if data:
                yield data


def clean(value):
    return " ".join(str(value).split())[:240]


def day_rows(ics, calendar, first, stop):
    for event in Calendar.from_ical(ics).walk("VEVENT"):
        if str(event.get("STATUS", "")).upper() == "CANCELLED":
            continue
        start, end = event.start, event.end
        timed = isinstance(start, datetime)
        if timed:
            start = start.astimezone()
            end = end.astimezone()
            begin = start.date()
            # Exclusive end, including the local day immediately before midnight.
            last = max(start.timestamp(), end.timestamp() - 0.000001)
            finish = datetime.fromtimestamp(last).date()
        else:
            begin = start
            finish = max(start, end - timedelta(days=1))
        day = max(first, begin)
        title = clean(event.get("SUMMARY", ""))
        while day <= finish and day < stop:
            yield day.isoformat(), {
                "title": title, "calendar": calendar,
                "start": int(start.timestamp() * 1000) if timed else None,
                "continued": timed and day > begin,
            }
            day += timedelta(days=1)


def agenda(server, first, stop):
    if not 1 <= (stop - first).days <= 42:
        raise CalendarError("limit")
    dav = Dav(server, *json.loads(secret(server, "lookup")))
    calendars = dav.calendars()
    days = {}
    count = 0
    for path, calendar in calendars.items():
        # A day's padding covers every UTC offset as well as floating dates.
        for data in dav.objects(path, first - timedelta(days=1), stop + timedelta(days=1)):
            for key, row in day_rows(data, calendar, first, stop):
                count += 1
                if count > 6000:
                    raise CalendarError("limit")
                days.setdefault(key, []).append(row)
    for rows in days.values():
        rows.sort(key=lambda row: (row["start"] is not None, row["start"] or 0, row["title"]))
    return {"status": "ok" if calendars else "noCalendars", "days": days}


def main():
    import signal

    def timeout(*_):
        raise CalendarError("timeout")

    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(660 if sys.argv[1] == "pair" else 60)
    try:
        server = server_url(sys.stdin.read(4097))
        if sys.argv[1] == "pair":
            result = pair(server)
        elif sys.argv[1] == "open":
            open_browser(server + "/index.php/apps/calendar/")
            result = {"status": "ok"}
        elif sys.argv[1] == "read":
            result = agenda(server, date.fromisoformat(sys.argv[2]), date.fromisoformat(sys.argv[3]))
        else:
            raise CalendarError("serverError")
    except CalendarError as err:
        result = {"status": str(err)}
    except HTTPError as err:
        result = {"status": "auth" if err.code in (401, 403) else "serverError"}
    except (URLError, TimeoutError):
        result = {"status": "offline"}
    except subprocess.TimeoutExpired:
        result = {"status": "keyring"}
    except Exception:
        result = {"status": "serverError"}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
