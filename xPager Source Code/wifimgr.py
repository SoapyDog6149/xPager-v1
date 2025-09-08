# wifimgr.py
import network
import socket
import ure
import time
import os

ap_ssid = "X-Pager"
ap_password = "xpager1234"
ap_authmode = 3  # WPA2

NETWORK_PROFILES = 'wifi.dat'

wlan_ap = network.WLAN(network.AP_IF)
wlan_sta = network.WLAN(network.STA_IF)

server_socket = None

def get_connection():
    """return a working WLAN(STA_IF) instance or None"""
    if wlan_sta.isconnected():
        return wlan_sta

    connected = False
    try:
        time.sleep(3)
        if wlan_sta.isconnected():
            return wlan_sta

        profiles = read_profiles()
        wlan_sta.active(True)
        networks = wlan_sta.scan()

        AUTHMODE = {
            0: "open",
            1: "WEP",
            2: "WPA-PSK",
            3: "WPA2-PSK",
            4: "WPA/WPA2-PSK",
            5: "WPA3-PSK",
            6: "WPA2/WPA3-PSK",
            7: "WAPI-PSK"  # Adding potential extended modes
        }
        for ssid, bssid, channel, rssi, authmode, hidden in sorted(networks, key=lambda x: x[3], reverse=True):
            ssid = ssid.decode('utf-8')
            encrypted = authmode > 0
            auth_str = AUTHMODE.get(authmode, '?')
            print("ssid: %s chan: %d rssi: %d authmode: %s" % (ssid, channel, rssi, auth_str))
            if encrypted:
                if ssid in profiles:
                    password = profiles[ssid]
                    connected = do_connect(ssid, password)
                else:
                    print("skipping unknown encrypted network")
            else:
                connected = do_connect(ssid, None)
            if connected:
                break

    except Exception as e:  # Broadened to catch RuntimeError etc.
        print("exception in get_connection:", str(e))

    if not connected:
        # Return None to indicate setup mode needed
        return None

    return wlan_sta if connected else None

def read_profiles():
    try:
        with open(NETWORK_PROFILES) as f:
            lines = f.readlines()
    except OSError:
        return {}
    profiles = {}
    for line in lines:
        try:
            ssid, password = line.strip("\n").split(";")
            profiles[ssid] = password
        except ValueError:
            pass  # Skip malformed lines
    return profiles

def write_profiles(profiles):
    lines = []
    for ssid, password in profiles.items():
        lines.append("%s;%s\n" % (ssid, password))
    try:
        with open(NETWORK_PROFILES, "w") as f:
            f.write(''.join(lines))
    except OSError as e:
        print("Error writing profiles:", str(e))

def do_connect(ssid, password):
    if password is not None and len(password) == 0:
        password = None
    connected = False
    try:
        wlan_sta.active(False)
        time.sleep(0.1)
        wlan_sta.active(True)
        # Removed txpower config as it may not be supported and can cause issues
        if wlan_sta.isconnected():
            connected = True
        else:
            print('Trying to connect to %s...' % ssid)
            wlan_sta.connect(ssid, password)
            for retry in range(300):  # Increased retry for better connection chance
                status = wlan_sta.status()
                if status == network.STAT_GOT_IP:
                    connected = True
                    break
                elif status < 0:  # Error states
                    print("Connection error status:", status)
                    break  # connected remains False
                time.sleep(0.1)
                print('.', end='')
        if connected:
            print('\nConnected. Network config: ', wlan_sta.ifconfig())
        else:
            print('\nFailed. Not Connected to: ' + ssid)
        return connected
    except OSError as e:
        print("Connect error:", str(e))
        return False
    finally:
        if not connected:
            wlan_sta.disconnect()  # Clean up on failure

def send_header(client, status_code=200, content_length=None):
    try:
        client.sendall("HTTP/1.0 {} OK\r\n".format(status_code))
        client.sendall("Content-Type: text/html\r\n")
        if content_length is not None:
            client.sendall("Content-Length: {}\r\n".format(content_length))
        client.sendall("\r\n")
    except OSError:
        pass

def send_response(client, payload, status_code=200):
    content_length = len(payload)
    send_header(client, status_code, content_length)
    if content_length > 0:
        try:
            client.sendall(payload)
        except OSError:
            pass
    client.close()

def url_decode(s):
    s = s.replace('+', ' ')
    i = 0
    res = ''
    while i < len(s):
        if s[i] == '%' and i + 2 < len(s):
            res += chr(int(s[i+1:i+3], 16))
            i += 3
        else:
            res += s[i]
            i += 1
    return res

def handle_root(client):
    send_header(client)
    # Simplified UI: minimal CSS, list of SSIDs with password input if needed, no signal bars for RAM optimization
    head_html = """\
<!DOCTYPE html><html><head><style>
body{font-family:sans-serif;background:#f4f4f4;color:#333;padding:1rem;text-align:center;}
.container{max-width:100%;background:white;padding:1rem;border-radius:4px;}
h1{font-size:1.2rem;}
form{margin:0.5rem 0;}
input{padding:0.5rem;border:1px solid #ccc;border-radius:4px;}
input[type="submit"]{background:#007bff;color:white;border:none;cursor:pointer;}
.network-item{margin:0.5rem 0;}
@media (max-width: 320px){.container{padding:0.5rem;}}
</style></head><body><div class="container"><h1>Wi-Fi Networks</h1><ul>
    """
    client.sendall(head_html)

    try:
        networks = wlan_sta.scan()
        sorted_networks = sorted(networks, key=lambda x: x[3], reverse=True)  # Sort by RSSI
        AUTHMODE = {0: "open", 1: "WEP", 2: "WPA-PSK", 3: "WPA2-PSK", 4: "WPA/WPA2-PSK", 5: "WPA3-PSK", 6: "WPA2/WPA3-PSK", 7: "WAPI-PSK"}
        for ssid, bssid, channel, rssi, authmode, hidden in sorted_networks:
            try:
                ssid_str = ssid.decode('utf-8')
                if not ssid_str:
                    continue
                encrypted = authmode > 0
                lock = '🔒' if encrypted else ''
                escaped_ssid = ssid_str.replace('"', '&quot;')
                item_html = '<li class="network-item">' + ssid_str + ' ' + lock + '<form action="configure" method="post"><input type="hidden" name="ssid" value="' + escaped_ssid + '">'
                if encrypted:
                    item_html += '<input name="password" type="password" placeholder="Password" />'
                item_html += '<input type="submit" value="Connect" /></form></li>'
                client.sendall(item_html)
            except Exception as e:
                continue
    except Exception as e:
        error_html = '<li>Error scanning.</li>'
        client.sendall(error_html)

    foot_html = """\
</ul><h1>Other</h1><form action="configure" method="post">
<input name="ssid" type="text" placeholder="SSID" />
<input name="password" type="password" placeholder="Password" />
<input type="submit" value="Connect" />
</form></div></body></html>
    """
    client.sendall(foot_html)
    client.close()

def handle_configure(client, request):
    parts = request.split(b'\r\n\r\n', 1)
    ssid = ''
    password = None
    if len(parts) == 2:
        try:
            body = parts[1].decode('utf-8')
            params = {}
            for param in body.split('&'):
                if '=' in param:
                    k, v = param.split('=', 1)
                    params[k] = url_decode(v)
            ssid = params.get('ssid', '')
            if 'password' in params:
                password = params['password']
        except Exception as e:
            pass

    if len(ssid) == 0:
        send_response(client, "SSID required", status_code=400)
        return False
    if do_connect(ssid, password):
        response = """\
<!DOCTYPE html><html><body><div>Connected to %s</div></body></html>
        """ % ssid
        send_response(client, response)
        try:
            profiles = read_profiles()
        except OSError:
            profiles = {}
        profiles[ssid] = password if password is not None else ''
        write_profiles(profiles)
        return True
    else:
        response = """\
<!DOCTYPE html><html><body><div>Failed to connect to %s</div><button onclick="history.back()">Back</button></body></html>
        """ % ssid
        send_response(client, response)
        return False

def handle_not_found(client, url):
    send_response(client, "Not found: {}".format(url), status_code=404)

def stop():
    global server_socket
    if server_socket:
        try:
            server_socket.close()
        except OSError:
            pass
        server_socket = None
    wlan_ap.active(False)

def setup_ap(port=80):
    global server_socket
    addr = socket.getaddrinfo('0.0.0.0', port)[0][-1]
    stop()
    wlan_sta.active(True)
    wlan_ap.active(True)
    wlan_ap.config(essid=ap_ssid, password=ap_password, authmode=ap_authmode)
    server_socket = socket.socket()
    server_socket.bind(addr)
    server_socket.listen(1)
    server_socket.setblocking(False)
    print('AP started at 192.168.4.1')

def handle_server_once():
    if wlan_sta.isconnected():
        stop()
        return True
    if server_socket is None:
        return False  # Prevent accept on None
    try:
        client, addr = server_socket.accept()
        client.settimeout(5.0)
        request = b""
        try:
            while b"\r\n\r\n" not in request:
                chunk = client.recv(512)
                if not chunk:
                    break
                request += chunk
            extra = client.recv(1024)
            if extra:
                request += extra
        except OSError:
            pass
        if b"HTTP" not in request:
            client.close()
            return False
        try:
            url = ure.search(b"(?:GET|POST) /(.*?)(?:\\?.*?)? HTTP", request).group(1).decode("utf-8").rstrip("/")
        except Exception:
            try:
                url = ure.search(b"(?:GET|POST) /(.*?)(?:\\?.*?)? HTTP", request).group(1).rstrip("/")
            except:
                client.close()
                return False
        if url == "":
            handle_root(client)
        elif url == "configure":
            if handle_configure(client, request):
                return True
        else:
            handle_not_found(client, url)
        client.close()
    except OSError as e:
        # No client waiting, continue
        pass
    return False
