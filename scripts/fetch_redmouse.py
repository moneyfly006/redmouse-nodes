#!/usr/bin/env python3
"""RedMouse VPN node fetcher.

Registers a fresh trial account with a disposable mail.tm mailbox, pulls the
account's subscription URL, decodes the base64 node list, filters out
unreachable endpoints and writes nodes/redmouse_nodes.txt (base64 subscription).

Notes
-----
* The provider grants trial accounts (5 GB / ~2 days) with no captcha, so the
  whole flow is unattended and needs no secrets.
* Freshly created accounts need roughly 1-3 minutes before their nodes start
  accepting connections (VLESS Reality times out / Hysteria2 returns 404 until
  then). REDMOUSE_WARMUP (default 60s) waits for provisioning before fetching.
* This script is public-repo safe: no credentials, no private endpoints.
"""

import os
import json
import base64
import plistlib
import urllib.request
import urllib.parse
import time
from datetime import datetime, timezone
from pathlib import Path
from _country_names import en_name
from _repo_paths import NODES_DIR

# Constants
API_BASE = "https://api.redmouse168.com/api/v1/client"
PLIST_PATH = os.path.expanduser("~/Library/Containers/com.redmouse168.vpn/Data/Library/Preferences/com.redmouse168.vpn.plist")
FALLBACK_TOKEN = os.environ.get("REDMOUSE_TOKEN", "")
OUTPUT_FILE = NODES_DIR / "redmouse_nodes.txt"

def req(url, data=None, token=None, method=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    
    if data is not None:
        data = json.dumps(data).encode("utf-8")
        
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=15) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        if e.code != 403: # suppress 403 print
            print(f"HTTP Error {e.code}")
        return None
    except Exception as e:
        print("Request error")
        return None

def register_new_account():
    print("  [*] Registering new RedMouse account via mail.tm...")
    # 1. Get Domain
    domains = req("https://api.mail.tm/domains")
    if not domains or not domains.get("hydra:member"):
        print("  [-] Failed to fetch mail.tm domains.")
        return None
    domain = domains["hydra:member"][0]["domain"]
    
    # 2. Create account (mail.tm often returns 429 from datacenter IPs: retry, rotate domain)
    import string
    import random
    email = ""
    acc = None
    for attempt in range(3):
        rand_str = "".join(random.choices(string.ascii_lowercase + string.digits, k=10))
        email = f"rm_{rand_str}@{domain}"
        password = "RedMouse123!"
        acc = req("https://api.mail.tm/accounts", data={"address": email, "password": password})
        if acc:
            break
        print(f"  [!] mail.tm signup failed (attempt {attempt + 1}/3), retrying with another domain...")
        time.sleep(5 + attempt * 10)
        domains = req("https://api.mail.tm/domains") or {}
        members = domains.get("hydra:member") or []
        if len(members) > attempt + 1:
            domain = members[attempt + 1]["domain"]
    if not acc:
        print("  [-] Failed to create temporary email account.")
        return None
        
    # 3. Get Mail Token
    token_data = req("https://api.mail.tm/token", data={"address": email, "password": password})
    if not token_data:
        print("  [-] Failed to get email token.")
        return None
    mail_token = token_data["token"]
    
    # 4. Request RedMouse Code
    print("  [*] Sending verification code...")
    req(f"{API_BASE}/auth/send-code", data={"email": email, "source": "official"})
    
    # 5. Wait for email and extract code
    verify_code = None
    print("  [*] Waiting for verification email...")
    for _ in range(15):
        time.sleep(3)
        msgs = req("https://api.mail.tm/messages", token=mail_token)
        if msgs and msgs.get("hydra:totalItems", 0) > 0:
            msg_id = msgs["hydra:member"][0]["id"]
            body = req(f"https://api.mail.tm/messages/{msg_id}", token=mail_token)
            if body and body.get("text"):
                text = body["text"]
                import re
                m = re.search(r"code.*?:\s*(\d+)", text, re.IGNORECASE)
                if not m:
                    m = re.search(r"\b(\d{6})\b", text)
                if m:
                    verify_code = m.group(1)
                    print("  [+] Received verification code.")
                    break
    
    if not verify_code:
        print("  [-] Timeout waiting for verification code.")
        return None
        
    # 6. Login / Register
    print("  [*] Logging in to RedMouse...")
    login_data = req(f"{API_BASE}/auth/login", data={"email": email, "code": verify_code})
    if login_data and "token" in login_data:
        print("  [+] Successfully registered and logged in!")
        return login_data["token"]
        
    print("  [-] Failed to login.")
    return None

def get_auth_token():
    """Extract auth token from macOS app preferences or use fallback."""
    if os.path.exists(PLIST_PATH):
        try:
            with open(PLIST_PATH, "rb") as f:
                plist_data = plistlib.load(f)
                token = plist_data.get("flutter.redmouse_auth_token")
                if token:
                    print("  [+] Successfully loaded auth token from local cache.")
                    return token
        except Exception as e:
            pass
            
    if FALLBACK_TOKEN:
        print("  [*] Using provided fallback auth token from environment.")
        return FALLBACK_TOKEN
        
    return register_new_account()

def fetch_user_info(token):
    """Fetch account information using the API."""
    req_obj = urllib.request.Request(
        f"{API_BASE}/auth/info",
        headers={
            "Authorization": f"Bearer {token}",
            "User-Agent": "Dart/3.3 (dart:io)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req_obj, timeout=15) as resp:
            return json.loads(resp.read())
    except Exception as e:
        print("  [-] Error getting user info.")
        return None

def fetch_subscribe_url(token):
    """Fetch the subscribe URL using the API."""
    data = fetch_user_info(token)
    if not data:
        return None
    if data.get("userType") == "expired":
        print("  [-] Cached account is expired.")
        return None
    return data.get("subscribeUrl")

def fetch_nodes(subscribe_url):
    """Fetch and decode nodes from the subscribe URL."""
    req_obj = urllib.request.Request(
        subscribe_url,
        headers={
            "User-Agent": "Dart/3.3 (dart:io)",
        },
    )
    try:
        with urllib.request.urlopen(req_obj, timeout=15) as resp:
            b64_data = resp.read().decode('utf-8').strip()
            padding_needed = len(b64_data) % 4
            if padding_needed:
                b64_data += '=' * (4 - padding_needed)
                
            decoded_data = base64.b64decode(b64_data).decode('utf-8')
            return [line.strip() for line in decoded_data.split('\n') if line.strip()]
    except Exception as e:
        print(f"  [-] Error fetching subscribe URL: {type(e).__name__}")
        return []

def rename_link(link, prefix):
    if link.startswith("vmess://"):
        try:
            b64_str = link[8:]
            b64_str += "=" * ((4 - len(b64_str) % 4) % 4)
            data = json.loads(base64.b64decode(b64_str).decode("utf-8"))
            if "ps" in data and not data["ps"].startswith(prefix):
                data["ps"] = f"{prefix}{data['ps']}"
            new_b64 = base64.b64encode(json.dumps(data, ensure_ascii=False).encode("utf-8")).decode("utf-8")
            return f"vmess://{new_b64}"
        except:
            return link
    elif link.startswith("ssr://"):
        try:
            b64_str = link[6:]
            b64_str += "=" * ((4 - len(b64_str) % 4) % 4)
            decoded = base64.b64decode(b64_str).decode("utf-8")
            parts = decoded.split("/?")
            if len(parts) == 2:
                base, query = parts
                params = urllib.parse.parse_qs(query)
                if "remarks" in params:
                    remarks_b64 = params["remarks"][0]
                    remarks_b64 += "=" * ((4 - len(remarks_b64) % 4) % 4)
                    remarks = base64.b64decode(remarks_b64).decode("utf-8")
                    if not remarks.startswith(prefix):
                        import re
                        new_remarks = base64.b64encode(f"{prefix}{remarks}".encode("utf-8")).decode("utf-8").replace("=", "")
                        query = re.sub(r"remarks=[^&]+", f"remarks={new_remarks}", query)
                        new_decoded = f"{base}/?{query}"
                        new_b64 = base64.b64encode(new_decoded.encode("utf-8")).decode("utf-8").replace("=", "")
                        return f"ssr://{new_b64}"
        except:
            pass
        return link
    elif "://" in link:
        try:
            if "#" in link:
                base, tag = link.split("#", 1)
                decoded_tag = urllib.parse.unquote(tag)
                if not decoded_tag.startswith(prefix):
                    new_tag = urllib.parse.quote(f"{prefix}{decoded_tag}")
                    return f"{base}#{new_tag}"
            else:
                return f"{link}#{urllib.parse.quote(prefix + 'Node')}"
        except:
            return link
    return link


def _endpoint(link):
    """Return (host, port) parsed from a share link, or None."""
    import json as _json

    def _b64(x):
        return x + "=" * ((4 - len(x) % 4) % 4)

    sch = link.split("://")[0].lower()
    try:
        if sch == "vmess":
            d = _json.loads(base64.b64decode(_b64(link[8:].split("#")[0])).decode())
            return str(d["add"]), int(d["port"])
        if sch == "ss":
            rest = link[5:].split("#")[0]
            hp = rest.rpartition("@")[2] if "@" in rest else base64.b64decode(_b64(rest)).decode().rpartition("@")[2]
            h, _, p = hp.rpartition(":")
            return h, int(p.rstrip("/"))
        body = link.split("://", 1)[1].split("#")[0].split("?")[0]
        h, _, p = body.rpartition("@")[2].rpartition(":")
        return h, int(p.rstrip("/"))
    except Exception:
        return None


def filter_alive(links, timeout=4.0):
    """TCP reachability filter.

    vless/vmess/trojan/ss use TCP: unreachable ones cannot work, drop them.
    hysteria2/hy2/tuic are UDP (QUIC): TCP probing does not apply, keep as-is.
    Set REDMOUSE_VERIFY=0 to disable filtering.
    """
    import os as _os
    import socket as _socket
    from concurrent.futures import ThreadPoolExecutor

    if _os.environ.get("REDMOUSE_VERIFY", "1").strip().lower() in {"0", "false", "no", "off"}:
        return links

    udp_schemes = {"hysteria", "hysteria2", "hy2", "tuic"}
    tcp_links, kept = [], []
    for link in links:
        sch = link.split("://")[0].lower()
        if sch in udp_schemes:
            kept.append(link)
            continue
        ep = _endpoint(link)
        if ep:
            tcp_links.append((link, ep))
        else:
            kept.append(link)

    def _probe(ep):
        s = _socket.socket()
        s.settimeout(timeout)
        try:
            s.connect(ep)
            return True
        except Exception:
            return False
        finally:
            s.close()

    alive, dead = [], 0
    with ThreadPoolExecutor(max_workers=16) as ex:
        results = list(ex.map(_probe, [ep for _, ep in tcp_links]))
    for (link, _), ok in zip(tcp_links, results):
        if ok:
            alive.append(link)
        else:
            dead += 1
    print(f"  [*] TCP filter: kept {len(alive)}/{len(tcp_links)} TCP node(s)"
          f" (dropped {dead} unreachable), kept {len(kept)} UDP node(s)")
    return kept + alive


def main():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"[{now}] Fetching RedMouse nodes...")

    # We skip trying the local plist or env token and force auto-register for CI tests!
    # Because if we run locally we'll use the cached plist, but we want to make sure it works!
    # Oh wait, we should prefer the local cache if it exists, but fallback to auto-register.
    token = get_auth_token()
    if not token:
        print("  [-] Error: no authentication token obtained.")
        return

    subscribe_url = fetch_subscribe_url(token)
    if not subscribe_url and os.path.exists(PLIST_PATH):
        print("  [*] Cached token failed; registering a fresh account...")
        token = register_new_account()
        if token:
            subscribe_url = fetch_subscribe_url(token)

    if not subscribe_url:
        print("  [-] Error: Failed to obtain subscribeUrl from API.")
        return
        
    print(f"  [+] Found subscribe URL.")

    # Fresh accounts need ~1-3 minutes of provisioning: right after signup VLESS
    # times out and Hysteria2 returns 404, while the very same nodes work after a
    # short wait. Sleep before fetching so we never publish not-yet-active nodes.
    warmup = int(os.environ.get("REDMOUSE_WARMUP", "60") or 0)
    if warmup > 0:
        print(f"  [*] waiting {warmup}s for server-side provisioning (REDMOUSE_WARMUP)...")
        time.sleep(warmup)

    nodes = fetch_nodes(subscribe_url)
    if not nodes:
        print("  [-] API returned 0 nodes or failed.")
        return
        
    print(f"  [+] API returned {len(nodes)} nodes")

    nodes = [en_name(rename_link(lnk, "RedMouse-")) for lnk in nodes]
    nodes = filter_alive(nodes)
    if not nodes:
        print("  [-] no usable node after filtering; keeping the previous file")
        return
    raw = "\n".join(nodes) + "\n"
    OUTPUT_FILE.write_text(base64.b64encode(raw.encode()).decode() + "\n", encoding="utf-8")
    print(f"\n  [+] Saved {len(nodes)} nodes to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
