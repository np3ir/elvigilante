"""Is there a newer release? Asked to GitHub at most every few hours; nothing about the owner is sent."""
import json
import re
import threading
import time
import urllib.request

LATEST = 'https://api.github.com/repos/np3ir/elvigilante/releases/latest'
EVERY = 6 * 3600
RETRY = 600                 # after a failed check


def _fetch() -> str:
    ask = urllib.request.Request(LATEST, headers={'User-Agent': 'elvigilante', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(ask, timeout=8) as got:
        return json.load(got).get('tag_name') or ''


def _number(version: str):
    found = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', version or '')
    return tuple(map(int, found.groups())) if found else None


class Checker:
    def __init__(self, current: str, fetch=_fetch):
        self.current, self.fetch = current, fetch
        self._lock, self._at, self._latest = threading.Lock(), None, ''

    def newer(self) -> str:
        """The newer version's number, or '' when there is none (or it can't be known)."""
        mine = _number(self.current)
        if not mine:
            return ''
        with self._lock:
            if self._at is None or time.monotonic() - self._at > EVERY:
                self._at = time.monotonic()
                try:
                    self._latest = self.fetch()
                except Exception:          # offline, rate limit: try again sooner
                    self._at -= EVERY - RETRY
            theirs = _number(self._latest)
        return self._latest.lstrip('v') if theirs and theirs > mine else ''
