import time
import socket
import ujson
import _thread
import machine
from esp32 import wake_on_ext0
import network
import lvgl as lv
import gc
import ussl
import ntptime

# Dictionary representing the morse code chart
MORSE_CODE_DICT = { 'A':'.-', 'B':'-...',
                    'C':'-.-.', 'D':'-..', 'E':'.',
                    'F':'..-.', 'G':'--.', 'H':'....',
                    'I':'..', 'J':'.---', 'K':'-.-',
                    'L':'.-..', 'M':'--', 'N':'-.',
                    'O':'---', 'P':'.--.', 'Q':'--.-',
                    'R':'.-.', 'S':'...', 'T':'-',
                    'U':'..-', 'V':'...-', 'W':'.--',
                    'X':'-..-', 'Y':'-.--', 'Z':'--..'
                    }

REVERSE_DICT = {v: k for k, v in MORSE_CODE_DICT.items()}

# Function to decrypt the string
def decrypt(message):
    message += ' '

    decipher = []
    citext = ''
    i = 0
    for letter in message:
        # checks for space
        if (letter != ' '):
            i = 0
            citext += letter

        else:
            i += 1
            if i == 2 :
                decipher.append(' ')
            else:
                decipher.append(REVERSE_DICT.get(citext, ''))
                citext = ''
    return ''.join(decipher)
    
last_id = None
latest_msgs = []

username_prefix = "D"
message_count = 0
content_height = 0
ntfy_connected = False
wifi_connected = False
skipped = False
current_frequency = '98520'
utc_offset_hours = 8
UTC_OFFSET = utc_offset_hours * 3600

def run():  #main func.
    global username_prefix, message_count, content_height, ntfy_connected, wifi_connected, skipped, current_frequency, utc_offset_hours, UTC_OFFSET

    main_screen = lv.scr_act()

    # fonts and splash initialise
    import fs_driver
    fs_drive_letter = 'X'
    fs_font_driver = lv.fs_drv_t()
    fs_driver.fs_register(fs_font_driver, fs_drive_letter)

    elon_x_35 = lv.font_load(f"{fs_drive_letter}:fonts/elon_x_35.bin")

    # x font with single letter style init
    x_35_style = lv.style_t()
    x_35_style.init()
    x_35_style.set_text_font(elon_x_35) #load the font with special x only

    # black bg styles etc
    stylebg = lv.style_t()
    stylebg.init()
    stylebg.set_bg_opa(lv.OPA.COVER)
    stylebg.set_bg_color(lv.color_hex(0x333333))
    stylebg.set_border_color(lv.color_hex(0x333333))
    stylebg.set_border_width(10)
    stylebg.set_radius(0)

    # background itself
    newbg = lv.obj(main_screen)
    newbg.add_style(stylebg, 0)
    newbg.set_size(320, 240)
    newbg.align(lv.ALIGN.CENTER, 0, 0)

    # version text below logo
    versiontext = lv.label(main_screen)
    versiontext.set_recolor(True)
    versiontext.set_text(f"#eeebf4 VERSION 1.0.2 #")
    versiontext.align(lv.ALIGN.CENTER, 0, 15)

    # x text iteself
    x_logo = lv.label(main_screen)
    x_logo.set_recolor(True)
    x_logo.set_text(f"#eeebf4 𝕏#")
    x_logo.align(lv.ALIGN.CENTER, -50, -12)
    x_logo.add_style(x_35_style, 0)

    futura_30 = lv.font_load(f"{fs_drive_letter}:fonts/futura_30.bin") #load the font with "pager" only

    # Futura Size 30 Style init
    futura_30_style = lv.style_t()
    futura_30_style.init()
    futura_30_style.set_text_font(futura_30)

    templogotxt = lv.label(main_screen)
    templogotxt.set_recolor(True)
    templogotxt.set_text(f"#eeebf4 Pager#")
    templogotxt.align(lv.ALIGN.CENTER, 20, -10)
    templogotxt.add_style(futura_30_style, 0)

    # boot status
    statwifi = lv.label(main_screen)
    statwifi.set_recolor(True)
    statwifi.align(lv.ALIGN.BOTTOM_LEFT, 0, 0)

    # wifi txt
    statwifi.set_text("#eeebf4 CONNECTING TO WIFI... #")

    wlan = network.WLAN(network.STA_IF)

    # the common button style
    style_btn = lv.style_t()
    style_btn.init()
    style_btn.set_radius(0)
    style_btn.set_bg_opa(lv.OPA.COVER)
    style_btn.set_bg_color(lv.color_hex(0xb2a7c1))
    style_btn.set_border_color(lv.color_hex(0x525168))
    style_btn.set_border_opa(lv.OPA._70)
    style_btn.set_border_width(2)
    style_btn.set_text_color(lv.color_white())
    gc.collect()

    style_btn_pressed = lv.style_t()
    style_btn_pressed.init()
    style_btn_pressed.set_bg_color(lv.color_hex(0x53a03c))
    style_btn_pressed.set_bg_grad_color(lv.palette_darken(lv.PALETTE.RED, 3))
    gc.collect()

    # wifi skipper
    skip_btn = lv.btn(main_screen)
    skip_btn.set_size(100, 30)
    skip_btn.align(lv.ALIGN.BOTTOM_RIGHT, 0, -20)
    skip_label = lv.label(skip_btn)
    skip_label.set_text("SKIP WIFI")
    skip_label.center()
    skip_btn.add_style(style_btn, 0)
    skip_btn.add_flag(lv.obj.FLAG.HIDDEN)

    def skip_event_cb(e): # when skipped:
        global skipped #update the variable of skipped outside the function to True rather than default false.
        skipped = True
        connect_timer._del() #end the timer
        skip_btn.add_flag(lv.obj.FLAG.HIDDEN)

    skip_btn.add_event_cb(skip_event_cb, lv.EVENT.CLICKED, None) #its click event

    from wifimgr import get_connection, setup_ap, handle_server_once, stop
    from main import wifimgr_connect
    conn = wifimgr_connect() #call from main as per wifimgr
    if conn:
        wifi_connected = True
    else:
        # if there arent any networks known, start the access point to connect through another device through the IP.
        setup_ap()
        statwifi.set_text("#eeebf4 Go to 192.168.4.1 for connection (GITHUB)#") #connect to cyd access point on the IP and enter network creditentials
    # timer to check connection and show skip button after 15 seconds
    connect_timeout = 15
    count = 0

    def connect_timer_cb(te): # don't exit boot is wifi isnt init yet and skip timer
        nonlocal count
        global wifi_connected
        count += 1
        if wlan.isconnected():
            wifi_connected = True
            te._del()
            return
        if count >= connect_timeout:
            skip_btn.clear_flag(lv.obj.FLAG.HIDDEN)

    connect_timer = lv.timer_create(connect_timer_cb, 1000, None)

    while not wifi_connected and not skipped: #keep active
        lv.task_handler()
        if handle_server_once():
            wifi_connected = True
        time.sleep_ms(10)

    if skipped: #if skipped
        stop()
        wlan.active(False)
    elif wifi_connected:
        stop()

    # update status text
    if wifi_connected:
        statwifi.set_text("#eeebf4 CONNECTED! SYNCING TIME... #")
        lv.task_handler()
        time.sleep_ms(500)
        try:  #attempt to set the time
            ntptime.settime()
            statwifi.set_text("#eeebf4 TIME SYNCED! #")
        except Exception as e:  #elif exception and cannot set tie, set text as fail
            statwifi.set_text("#ff0000 TIME SYNC FAILED #")
        time.sleep(2)
    else:
        statwifi.set_text("#eeebf4 SKIPPED WIFI... #") #if skipped
        time.sleep(1)

    def save_settings():
        with open('settings.txt', 'w') as f:
            ujson.dump({'message_count': message_count, 'frequency': current_frequency, 'utc_offset_hours': utc_offset_hours}, f)
        gc.collect()
    # load the settings
    try:
        with open('settings.txt', 'r') as f:
            data = ujson.load(f)
            message_count = data.get('message_count', 0)
            current_frequency = data.get('frequency', '98520')
            utc_offset_hours = data.get('utc_offset_hours', 8)
            UTC_OFFSET = utc_offset_hours * 3600
    except:
        save_settings()

    def fetch_messages(): #fetch from ntfy server
        global ntfy_connected, wifi_connected, last_id, latest_msgs #define global vars
        wifi_connected = wlan.isconnected() #set the status
        if not wifi_connected: #if no wifi don't connect to web server
            ntfy_connected = False
            return False
        HOST = "ntfy.sh"
        PORT = 80
        PATH = f"/ECAPS{current_frequency}/json?poll=1&limit=10" #request path
        if last_id:
            PATH += f"&since={last_id}"
        else:
            PATH += "&since=all"
        try:
            s = socket.socket()
            s.settimeout(5)
            s.connect((HOST, PORT))
            request = f"GET {PATH} HTTP/1.1\r\n"
            request += f"Host: {HOST}\r\n"
            request += "Accept: application/x-ndjson\r\n"
            request += "Connection: close\r\n\r\n"
            s.sendall(request.encode())
            # Skip headers
            while True:
                hdr = s.readline() #read each line in json file
                if not hdr or hdr == b"\r\n":
                    break
            temp_msgs = []
            last_id_new = last_id
            while True:
                line = s.readline() #read
                if not line:
                    break
                try: #basic exception
                    obj = ujson.loads(line) #json proccessing, treat as dict type
                    if obj.get("event") == "message": #IF event is a message
                        text = obj.get("message") or "" #get item from dict
                        if text: #append to the list
                            try: #morse decode
                                text_split = text.split(": ", 1)
                                text_d = decrypt(text_split[1])
                                if text_d.strip():
                                    temp_msgs.append(text_split[0] + ": " + text_d)
                                else:
                                    temp_msgs.append(text)
                            except Exception: #elif fail
                                temp_msgs.append(text)
                            last_id_new = obj.get("id", last_id_new)            
                except:
                    pass
            s.close() #close connection
            last_id = last_id_new
            added = False
            if temp_msgs: #message list proccessing
                latest_msgs += temp_msgs  # append new messages at the end for old to new order
                if len(latest_msgs) > 100: #message limit set!!!!
                    latest_msgs = latest_msgs[-100:]
                added = True
            ntfy_connected = True #if fetch properly, set the conn stat to true
            gc.collect()
            return added
        except Exception:
            ntfy_connected = False
            gc.collect()
            return False

    if wifi_connected:
        fetch_messages()

    # cleanup boot
    versiontext.delete()
    templogotxt.delete()
    x_logo.delete()
    statwifi.delete()
    skip_btn.delete()
    x_35_style = None
    futura_30_style = None
    elon_x_35 = None
    futura_30 = None
    gc.collect()

    # main style init

    # common fonts init
    # load fonts from file
    b612_reg_16 = lv.font_load(f"{fs_drive_letter}:fonts/b612_regular_16.bin")
    b612_reg_10 = lv.font_load(f"{fs_drive_letter}:fonts/b612_regular_10.bin")
    gc.collect()

    # B612 Size 16 Style init
    B612_reg_16_style = lv.style_t()
    B612_reg_16_style.init()
    B612_reg_16_style.set_text_font(b612_reg_16)
    B612_reg_16_style.set_text_color(lv.color_hex(0xeeebf4))
    gc.collect()

    # B612 Size 10 Style init
    B612_reg_10_style = lv.style_t()
    B612_reg_10_style.init()
    B612_reg_10_style.set_text_font(b612_reg_10)
    gc.collect()

    # input area styling
    ta_style = lv.style_t()
    ta_style.init()
    ta_style.set_bg_color(lv.color_hex(0x333333))
    ta_style.set_text_color(lv.color_hex(0xFFFFFF))
    ta_style.set_border_color(lv.color_hex(0x525168))
    ta_style.set_border_width(2)
    ta_style.set_radius(5)
    ta_style.set_pad_all(5)
    gc.collect()

    # tabs init
    tabview = lv.tabview(main_screen, lv.DIR.TOP, 50)
    tabview.set_size(320, 240)
    tabview.center()
    tabview.set_style_bg_opa(0, 0)
    gc.collect()

    # tab style init
    tab_hdr = tabview.get_tab_btns()
    tab_hdr.add_style(style_btn, 0)
    tab_hdr.add_style(style_btn_pressed, lv.STATE.PRESSED)
    tab_hdr.add_style(style_btn_pressed, lv.STATE.CHECKED)
    gc.collect()

    # tab add three
    tab_ident = tabview.add_tab("IDENT")
    gc.collect()
    tab_messages = tabview.add_tab("MESSAGES")
    gc.collect()
    tab_settings = tabview.add_tab("SETTINGS")
    gc.collect()

    # disable scrolling text on tab label (on by default lvgl)
    for i in range(tab_hdr.get_child_cnt()):
        btn = tab_hdr.get_child(i)
        lbl = btn.get_child(0)
        lbl.scroll_to_view_recursive(lv.ANIM.OFF)
    gc.collect()

    # wifi symbol
    wifi_symbols = []
    for tab in [tab_ident, tab_messages, tab_settings]:
        sym = lv.label(tab)
        sym.set_recolor(True)
        sym.set_text(f"#eeebf4 {lv.SYMBOL.WIFI} #")
        sym.align(lv.ALIGN.TOP_RIGHT, -10, -1)
        wifi_symbols.append(sym)
        gc.collect()

    # MESSAGES page container in MESSAGES tab
    cont_chat = lv.obj(tab_messages)
    cont_chat.set_size(310, 140)
    cont_chat.align(lv.ALIGN.TOP_MID, 0, 20)
    cont_chat.set_style_bg_opa(0, 0)
    cont_chat.set_style_border_width(0, 0)
    cont_chat.set_scroll_dir(lv.DIR.VER)
    gc.collect()

    # main page
    label_home = lv.label(tab_ident)
    label_home.set_recolor(True)
    label_home.set_text(f"#eeebf4 IDENT #")
    label_home.add_style(B612_reg_16_style, 0)
    label_home.align(lv.ALIGN.CENTER, 0, -80)
    gc.collect()

    # time date
    livetime = lv.label(tab_ident)
    livetime.set_recolor(True)
    livetime.align(lv.ALIGN.TOP_LEFT, 1, 15)
    livetime.set_text(f"#eeebf4 --:--:-- UTC+8 #")
    livetime.add_style(B612_reg_16_style, 0)
    gc.collect()

    livedate = lv.label(tab_ident)
    livedate.set_recolor(True)
    livedate.align(lv.ALIGN.TOP_RIGHT, -1, 15)
    livedate.set_text(f"#eeebf4 -- MON YYYY #")
    livedate.add_style(B612_reg_16_style, 0)
    gc.collect()

    livetimezulu = lv.label(tab_ident)
    livetimezulu.set_recolor(True)
    livetimezulu.align(lv.ALIGN.TOP_LEFT, 1, 32)
    livetimezulu.set_text(f"#eeebf4 --:--:-- z #")
    livetimezulu.add_style(B612_reg_10_style, 0)
    gc.collect()

    # months shortform
    MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN","JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

    # update time etc
    def update_all_time():
        global UTC_OFFSET, utc_offset_hours
        try:
            current_timestamp = time.time()
            local_timestamp = current_timestamp + UTC_OFFSET
            local_time = time.localtime(local_timestamp)
            y, mo, d, h, mi, s, wd, yd = local_time
            offset_sign = '+' if utc_offset_hours >= 0 else ''
            livetime.set_text(f"#eeebf4 {h:02d}:{mi:02d}:{s:02d} UTC{offset_sign}{utc_offset_hours} #")
            livedate.set_text(f"#eeebf4 {d:02d} {MONTHS[mo-1]} {y} #")
            utc_time = time.localtime(current_timestamp)
            zy, zmo, zd, zh, zmi, zs, _, _ = utc_time
            livetimezulu.set_text(f"#eeebf4 {zh:02d}:{zmi:02d}:{zs:02d} z #")
        except:
            pass  # in case time not set

    # ssid text on home
    ssidtxttitle = lv.label(tab_ident)
    ssidtxttitle.set_recolor(True)
    ssidtxttitle.set_text(f"#eeebf4 WIFI SSID#")
    ssidtxttitle.add_style(B612_reg_16_style, 0)
    ssidtxttitle.align(lv.ALIGN.TOP_RIGHT, 1, 60)
    gc.collect()

    ssidtxt = lv.label(tab_ident)
    ssidtxt.set_recolor(True)
    ssidtxt.set_text(f"#eeebf4 ------#")
    ssidtxt.add_style(B612_reg_10_style, 0)
    ssidtxt.align(lv.ALIGN.TOP_RIGHT, 1, 78)
    gc.collect()

    # IP(v4) Text Display
    ipaddresstxttitle = lv.label(tab_ident)
    ipaddresstxttitle.set_recolor(True)
    ipaddresstxttitle.set_text(f"#eeebf4 IP ADDRESS#")
    ipaddresstxttitle.add_style(B612_reg_16_style, 0)
    ipaddresstxttitle.align(lv.ALIGN.TOP_LEFT, 1, 60)
    gc.collect()

    ipaddresstxt = lv.label(tab_ident)
    ipaddresstxt.set_recolor(True)
    ipaddresstxt.set_text(f"#eeebf4 ---.---.---.---#")
    ipaddresstxt.add_style(B612_reg_10_style, 0)
    ipaddresstxt.align(lv.ALIGN.TOP_LEFT, 1, 78)
    gc.collect()

    # set IP after creation
    if wlan.isconnected():
        ip = wlan.ifconfig()[0]
        ssid_display = wlan.config('essid')
        
        ipaddresstxt.set_text(f"#eeebf4 {ip}#")
        ssidtxt.set_text(f"#eeebf4 {ssid_display}#")
        
        ntfy_connected = True
    else:
        ipaddresstxt.set_text(f"#eeebf4 Not Connected#")
        ssidtxt.set_text(f"#eeebf4 Not Connected#")
        
        ntfy_connected = False

    # MESSAGES PAGE
    label_chat = lv.label(tab_messages)
    label_chat.set_recolor(True)
    label_chat.set_text(f"#eeebf4 MESSAGES #")
    label_chat.add_style(B612_reg_16_style, 0)
    label_chat.align(lv.ALIGN.TOP_MID, 0, 0)
    gc.collect()

    # frequency current on msgs page
    current_freq_label = lv.label(tab_messages)
    current_freq_label.set_recolor(True)
    current_freq_label.add_style(B612_reg_16_style, 0)
    current_freq_label.align(lv.ALIGN.TOP_LEFT, 5, 0)
    gc.collect()

    # write new message button init
    new_msg_btn = lv.btn(tab_messages)
    new_msg_btn.set_size(100, 30)
    new_msg_btn.align(lv.ALIGN.BOTTOM_MID, 0, 0)
    new_msg_label = lv.label(new_msg_btn)
    new_msg_label.set_text("New Message")
    new_msg_label.center()
    new_msg_btn.add_style(style_btn, 0)
    gc.collect()

    # scroll to bottom button
    scroll_to_bottom_btn = lv.btn(tab_messages)
    scroll_to_bottom_btn.set_size(30, 30)
    scroll_to_bottom_btn.align(lv.ALIGN.BOTTOM_RIGHT, -10, -40)
    scroll_to_bottom_label = lv.label(scroll_to_bottom_btn)
    scroll_to_bottom_label.set_text(lv.SYMBOL.DOWN)
    scroll_to_bottom_label.center()
    scroll_to_bottom_btn.add_style(style_btn, 0)
    scroll_to_bottom_btn.add_flag(lv.obj.FLAG.HIDDEN)
    gc.collect()

    status_label = lv.label(cont_chat)
    status_label.set_recolor(True)
    status_label.add_style(B612_reg_10_style, 0)
    status_label.align(lv.ALIGN.CENTER, 0, 0)
    status_label.set_text("")
    gc.collect()

    # common message style
    message_style = lv.style_t()
    message_style.init()
    message_style.set_bg_opa(lv.OPA.COVER)
    message_style.set_radius(7)
    message_style.set_text_color(lv.color_hex(0xeeebf4))
    message_style.set_border_width(0)
    message_style.set_pad_all(4)
    message_style.set_text_font(b612_reg_10)
    gc.collect()

    # label pool for display
    label_pool = []
    for _ in range(100): #amount of labels to show!!!
        lbl = lv.label(cont_chat)
        lbl.set_long_mode(lv.label.LONG.WRAP)
        lbl.set_width(280)
        lbl.set_text("")
        lbl.add_flag(lv.obj.FLAG.HIDDEN)
        lbl.add_style(message_style, 0)
        label_pool.append(lbl)
    gc.collect()

    def update_wifi_symbols():
        color = 0xeeebf4 if ntfy_connected else 0xFF0000
        symbol_text = f"#{color:06x} {lv.SYMBOL.WIFI} #"
        for sym in wifi_symbols:
            sym.set_text(symbol_text)

    def refresh_ui(): #for refresh msg
        global content_height
        gc.collect()

        # hide all current labels
        for lbl in label_pool:
            lbl.add_flag(lv.obj.FLAG.HIDDEN)
            lbl.set_text("")

        status_label.set_text("")
        status_label.add_flag(lv.obj.FLAG.HIDDEN)
        if not latest_msgs: #if latest_msgs returned as False show no messages
            status_label.set_text("#eeebf4 No Messages Available #")
            status_label.clear_flag(lv.obj.FLAG.HIDDEN)
            update_wifi_symbols()
            lv.refr_now(None)
            return
        y = 0
        used_count = 0
        for msg in latest_msgs:
            if used_count >= len(label_pool):
                break
            if not msg:
                continue
            lbl = label_pool[used_count]

            user_letter = ""
            color = 0x218AFF  # set default same as E label because morse messes it up
            if len(msg) >= 4 and msg[1:3].isdigit() and msg[3] == ':':
                user_letter = msg[0].upper()
                if user_letter == "E":
                    color = 0x218AFF
                elif user_letter == "D":
                    color = 0xFFD700
            lbl.set_style_bg_color(lv.color_hex(color), 0)
            
            # label wrap
            lbl.set_text(msg)
            lbl.update_layout()
            label_height = lbl.get_height()
            if label_height < 20:
                label_height = 20
            lbl.set_pos(10, y)
            lbl.clear_flag(lv.obj.FLAG.HIDDEN)
            y += label_height + 10
            used_count += 1
        content_height = y
        cont_chat.update_layout()
        cont_chat.invalidate()
        update_wifi_symbols()
        lv.refr_now(None)

    def update_stuff(t):
        update_all_time()
        freq_str = f"{current_frequency[:3]}.{current_frequency[3:]}" #current freq display with dot xxx.xx
        current_freq_label.set_text(f"#eeebf4 {freq_str} #")

    update_timer = lv.timer_create(update_stuff, 1000, None)
    gc.collect()


    #scrolling
    def cont_chat_scroll_cb(e): 
        global content_height
        scroll_y = cont_chat.get_scroll_y()
        max_scroll = content_height - cont_chat.get_height()
        if max_scroll > 0 and scroll_y < max_scroll - 5:
            scroll_to_bottom_btn.clear_flag(lv.obj.FLAG.HIDDEN)
        else:
            scroll_to_bottom_btn.add_flag(lv.obj.FLAG.HIDDEN)

    cont_chat.add_event_cb(cont_chat_scroll_cb, lv.EVENT.SCROLL, None)
    gc.collect()

    def scroll_to_bottom_event_cb(e): 
        height = cont_chat.get_height()
        scroll_y = content_height - height
        cont_chat.scroll_to_y(max(0, scroll_y), lv.ANIM.ON)

    scroll_to_bottom_btn.add_event_cb(scroll_to_bottom_event_cb, lv.EVENT.CLICKED, None)
    gc.collect()
    ##
    def tabview_event_cb(e):
        global content_height
        active_tab = tabview.get_tab_act()
        if active_tab == 1:  # if on messages tab....
            fetch_messages()
            refresh_ui()
            height = cont_chat.get_height()
            scroll_y = content_height - height
            if scroll_y > 0:
                cont_chat.scroll_to_y(scroll_y, lv.ANIM.OFF)
            else:
                cont_chat.scroll_to_y(0, lv.ANIM.OFF)

    tabview.add_event_cb(tabview_event_cb, lv.EVENT.VALUE_CHANGED, None)
    gc.collect()

    def poll_ntfy(t=None):
        was_at_bottom = False
        active_tab = tabview.get_tab_act()
        if active_tab == 1:
            cont_height = cont_chat.get_height()
            max_scroll = content_height - cont_height
            if max_scroll <= 0:
                was_at_bottom = True
            else:
                scroll_y = cont_chat.get_scroll_y()
                if scroll_y >= max_scroll - 5:
                    was_at_bottom = True
        added = fetch_messages()
        update_wifi_symbols()
        refresh_ui()
        if added and was_at_bottom and active_tab == 1:
            cont_height = cont_chat.get_height()
            new_scroll = content_height - cont_height
            cont_chat.scroll_to_y(max(0, new_scroll), lv.ANIM.ON)

    update_wifi_symbols()
    refresh_ui()

    if wifi_connected:
        lv.timer_create(poll_ntfy, 10000, None)
    gc.collect()

    # SETTINGS PAGE
    label_settings = lv.label(tab_settings)
    label_settings.set_recolor(True)
    label_settings.set_text(f"#eeebf4 SETTINGS#")
    label_settings.add_style(B612_reg_16_style, 0)
    label_settings.align(lv.ALIGN.CENTER, 0, -80)
    gc.collect()

    # frequency selector at top
    freq_title = lv.label(tab_settings)
    freq_title.set_recolor(True)
    freq_title.set_text(f"#eeebf4 FREQUENCY#")
    freq_title.add_style(B612_reg_16_style, 0)
    freq_title.align(lv.ALIGN.TOP_MID, 0, 23)
    gc.collect()

    # freq warning to restart after change
    freq_warn = lv.label(tab_settings)
    freq_warn.set_recolor(True)
    freq_warn.set_text(f"#eeebf4 Please restart for changes to take effect!#")
    freq_warn.add_style(B612_reg_10_style, 0)
    freq_warn.align(lv.ALIGN.TOP_MID, 0, 38)
    gc.collect()
    
    freq_cont = lv.obj(tab_settings)
    freq_cont.set_size(200, 90)
    freq_cont.align(lv.ALIGN.TOP_MID, 0, 50)
    freq_cont.set_style_bg_opa(0, 0)
    freq_cont.set_style_border_width(0, 0)
    freq_cont.set_scroll_dir(lv.DIR.NONE)
    gc.collect()

    digits = list(map(int, current_frequency))
    digit_labels = []
    up_btns = []
    down_btns = []

    for i in range(5):
        # digits for freq xxx.xx while in theory xxxxx
        dig_lbl = lv.label(freq_cont)
        dig_lbl.set_text(str(digits[i]))
        dig_lbl.add_style(B612_reg_16_style, 0)
        x_pos = i * 30 + (15 if i == 3 else 0)  # Extra space for dot
        dig_lbl.align(lv.ALIGN.TOP_LEFT, x_pos, 30)
        digit_labels.append(dig_lbl)
        
        # up button
        up_btn = lv.btn(freq_cont)
        up_btn.set_size(20, 30)
        up_btn.align(lv.ALIGN.TOP_LEFT, x_pos, -3)
        up_lbl = lv.label(up_btn)
        up_lbl.set_text(lv.SYMBOL.UP)
        up_lbl.center()
        up_btn.add_style(style_btn, 0)
        up_btns.append(up_btn)
        
        # down button
        down_btn = lv.btn(freq_cont)
        down_btn.set_size(20, 30)
        down_btn.align(lv.ALIGN.TOP_LEFT, x_pos, 55)
        down_lbl = lv.label(down_btn)
        down_lbl.set_text(lv.SYMBOL.DOWN)
        down_lbl.center()
        down_btn.add_style(style_btn, 0)
        down_btns.append(down_btn)
    gc.collect()

    # dot
    dot_lbl = lv.label(freq_cont)
    dot_lbl.set_text(".")
    dot_lbl.add_style(B612_reg_16_style, 0)
    dot_lbl.align(lv.ALIGN.TOP_LEFT, 90, 30)
    gc.collect()

    def update_frequency():
        global current_frequency
        current_frequency = ''.join(map(str, digits))
        last_id = None
        save_settings()
        for i in range(5):
            digit_labels[i].set_text(str(digits[i]))
        poll_ntfy()

    for i in range(5):
        def up_cb(e, idx=i):
            step = 1 if idx < 4 else 5
            digits[idx] = (digits[idx] + step) % 10
            update_frequency()
            gc.collect()
        up_btns[i].add_event_cb(up_cb, lv.EVENT.CLICKED, None)

        def down_cb(e, idx=i):
            step = 1 if idx < 4 else 5
            digits[idx] = (digits[idx] - step) % 10
            update_frequency()
            gc.collect()
        down_btns[i].add_event_cb(down_cb, lv.EVENT.CLICKED, None)
    gc.collect()

    # restart button init
    restart_btn = lv.btn(tab_settings)
    restart_btn.set_size(150, 30)
    restart_btn.align(lv.ALIGN.TOP_MID, 0, 150)
    restart_btn.add_style(style_btn, 0)
    restart_label = lv.label(restart_btn)
    restart_label.set_text("Restart Device")
    restart_label.center()
    gc.collect()

    def restart_event_cb(e):
        machine.reset()

    restart_btn.add_event_cb(restart_event_cb, lv.EVENT.CLICKED, None)
    gc.collect()

    # utc offseter settings
    offset_title = lv.label(tab_settings)
    offset_title.set_recolor(True)
    offset_title.set_text(f"#eeebf4 UTC OFFSET#")
    offset_title.add_style(B612_reg_16_style, 0)
    offset_title.align(lv.ALIGN.TOP_MID, 0, 190)
    gc.collect()

    offset_lbl = lv.label(tab_settings)
    offset_lbl.set_recolor(True)
    offset_lbl.set_text(f"#eeebf4 {utc_offset_hours:+d} #")
    offset_lbl.add_style(B612_reg_16_style, 0)
    offset_lbl.align(lv.ALIGN.TOP_MID, 0, 210)
    gc.collect()

    offset_up_btn = lv.btn(tab_settings)
    offset_up_btn.set_size(30, 30)
    offset_up_btn.align(lv.ALIGN.TOP_MID, -40, 205)
    up_lbl = lv.label(offset_up_btn)
    up_lbl.set_text(lv.SYMBOL.UP)
    up_lbl.center()
    offset_up_btn.add_style(style_btn, 0)
    gc.collect()

    offset_down_btn = lv.btn(tab_settings)
    offset_down_btn.set_size(30, 30)
    offset_down_btn.align(lv.ALIGN.TOP_MID, 40, 205)
    down_lbl = lv.label(offset_down_btn)
    down_lbl.set_text(lv.SYMBOL.DOWN)
    down_lbl.center()
    offset_down_btn.add_style(style_btn, 0)
    gc.collect()

    def update_offset():
        global UTC_OFFSET, utc_offset_hours
        offset_lbl.set_text(f"#eeebf4 {utc_offset_hours:+d} #")
        UTC_OFFSET = utc_offset_hours * 3600
        save_settings()

    def offset_up_cb(e):
        global utc_offset_hours
        utc_offset_hours = min(14, utc_offset_hours + 1)
        update_offset()

    offset_up_btn.add_event_cb(offset_up_cb, lv.EVENT.CLICKED, None)

    def offset_down_cb(e):
        global utc_offset_hours
        utc_offset_hours = max(-12, utc_offset_hours - 1)
        update_offset()

    offset_down_btn.add_event_cb(offset_down_cb, lv.EVENT.CLICKED, None)
    gc.collect()

    # input msg
    def new_msg_event_cb(e):
        global message_count

        # input init
        input_screen = lv.obj()
        input_screen.set_size(320, 240)
        input_screen.add_style(stylebg, 0)
        input_screen.set_scroll_dir(lv.DIR.VER)
        gc.collect()

        # back button
        back_btn = lv.btn(input_screen)
        back_btn.set_size(50, 30)
        back_btn.align(lv.ALIGN.TOP_LEFT, 5, 5)
        back_label = lv.label(back_btn)
        back_label.set_text("< Back")
        back_label.center()
        back_btn.add_style(style_btn, 0)
        gc.collect()

        # text area show 
        ta = lv.textarea(input_screen)
        ta.set_size(300, 60)
        ta.align(lv.ALIGN.TOP_MID, 0, 40)
        ta.set_placeholder_text("Type here")
        ta.add_style(ta_style, 0)
        gc.collect()

        # keyboard from lvgl (no styles)
        kb = lv.keyboard(input_screen)
        kb.set_size(320, 120)
        kb.align(lv.ALIGN.BOTTOM_MID, 0, 0)
        kb.set_textarea(ta)
        gc.collect()

        # send button
        send_btn = lv.btn(input_screen)
        send_btn.set_size(60, 30)
        send_btn.align(lv.ALIGN.BOTTOM_RIGHT, -10, -130)
        send_label = lv.label(send_btn)
        send_label.set_text("Send")
        send_label.center()
        send_btn.add_style(style_btn, 0)
        gc.collect()

        # error label for send
        error_label = lv.label(input_screen)
        error_label.set_recolor(True)
        error_label.add_style(B612_reg_10_style, 0)
        error_label.align_to(send_btn, lv.ALIGN.OUT_LEFT_MID, -50, 0)
        error_label.set_long_mode(lv.label.LONG.WRAP)
        error_label.set_width(200)
        error_label.set_text("")
        gc.collect()

        def back_event_cb(e):
            lv.scr_load(main_screen)
            input_screen.delete()
            gc.collect()

        back_btn.add_event_cb(back_event_cb, lv.EVENT.CLICKED, None)

        def send_message(msg):
            try:
                s = socket.socket()
                s.settimeout(10)
                s.connect(("ntfy.sh", 80))
                request = f"POST /ECAPS{current_frequency} HTTP/1.1\r\nHost: ntfy.sh\r\nContent-Type: text/plain\r\nContent-Length: {len(msg)}\r\nConnection: close\r\n\r\n{msg}"
                s.sendall(request.encode())
                s.close()
            except Exception as e:
                pass

        def send_event_cb(e):
            global message_count
            msg = ta.get_text()
            if not msg:
                return
            if not ntfy_connected:
                error_label.set_text("#ff0000 No Stable WiFi Connection, try again later #")
                return
            error_label.set_text("")
            message_count += 1
            prefixed_msg = f"{username_prefix}{message_count}: {msg}"
            send_message(prefixed_msg)
            if message_count >= 99:
                message_count = 0
            save_settings()
            ta.set_text("")
            poll_ntfy()  # Poll immediately after sending to fetch the new message
            lv.scr_load(main_screen)
            input_screen.delete()
            gc.collect()

        send_btn.add_event_cb(send_event_cb, lv.EVENT.CLICKED, None)

        lv.scr_load(input_screen)
        gc.collect()
    new_msg_btn.add_event_cb(new_msg_event_cb, lv.EVENT.CLICKED, None)
    gc.collect()

    tab_ident.set_scroll_dir(lv.DIR.VER)
    gc.collect()

    tab_settings.set_scroll_dir(lv.DIR.VER)
    gc.collect()

    # inactivity
    last_activity = time.time()
    dimmed = False
    sleeping = False
    dim_overlay = None

    def reset_activity(e):
        nonlocal last_activity, dimmed, sleeping, dim_overlay
        last_activity = time.time()
        if sleeping:
            sleeping = False
        if dimmed:
            if dim_overlay:
                dim_overlay.delete()
                dim_overlay = None
            dimmed = False

    main_screen.add_event_cb(reset_activity, lv.EVENT.PRESSED, None)
    gc.collect()

    def timeout_sleep():
        nonlocal last_activity, dimmed, sleeping, dim_overlay
        inactive = time.time() - last_activity
        if inactive > 180 and not dimmed and not sleeping: #if 3 min passed since last activity, "dim"
            dimmed = True
            dim_overlay = lv.obj(lv.scr_act())
            dim_overlay.set_size(320, 240)
            dim_overlay.align(lv.ALIGN.CENTER, 0, 0)
            dim_overlay.set_style_bg_color(lv.color_black(), 0)
            dim_overlay.set_style_bg_opa(128, 0)
            dim_overlay.set_style_border_width(0, 0)
            dim_overlay.add_event_cb(reset_activity, lv.EVENT.PRESSED, None)
            gc.collect()
        if inactive > 240 and not sleeping: #if 4 min passed, then lightsleep
            sleeping = True
            if dim_overlay:
                dim_overlay.delete()
                dim_overlay = None
            dimmed = False
            wake_on_ext0(machine.Pin(36, machine.Pin.IN), 0)  # wake on touchscreen
            machine.lightsleep()
            sleeping = False
            last_activity = time.time()

    # main loop...
    loop_counter = 0
    while True:
        try:
            lv.task_handler()
            loop_counter += 1
            if loop_counter % 10 == 0:
                gc.collect()
            timeout_sleep()
            time.sleep_ms(10)
        except MemoryError:
            machine.reset()

