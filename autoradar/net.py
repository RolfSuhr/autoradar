"""HTTP mit Browser-Signatur (curl_cffi), Wiederholung bei Fehlern."""
import time
from curl_cffi import requests as _rq

_S = None


def session():
    global _S
    if _S is None:
        _S = _rq.Session(impersonate="chrome")
    return _S


def get(url, params=None, headers=None, timeout=30, tries=3):
    err = None
    for i in range(tries):
        try:
            r = session().get(url, params=params, headers=headers or {}, timeout=timeout)
            if r.status_code in (429, 503):
                raise RuntimeError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(2 + 4 * i)
    raise err
