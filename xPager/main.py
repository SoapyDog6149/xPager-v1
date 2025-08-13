# main.py
def wifimgr_connect():
    import wifimgr
    wlan = wifimgr.get_connection()
    if wlan is None:
        return False #if cant connect
    elif wlan:
        return True #if success
