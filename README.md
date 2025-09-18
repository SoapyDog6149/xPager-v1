> [!WARNING]
> This project is still in WIP; The program may not function as intended.



# 𝕏Pager

## Introduction

This is the code for 𝕏Pager, a simple pager system communicating through ECAPS - Electronic Communication Advanced Protocol System.

A rugged case designed for the Pager is available in the folder "Rugged Case"

It can read messages in standard Latin characters and also decrypt morse code.

It can write messages however in Latin characters only.

## Installation
Firstly, the CYD requires an install of LVGL + Micropython, you can follow the github link below to install LVGL + Micropython onto your device.

After verifying a nominal installation of LVGL + Micropython, delete the all current files in its drive except the display_driver.py, then upload the files in the folder "xPager" to your CYD device via an applicable IDE such as Thonny to its drive. 
Delete the provided display_driver.py in the xPager and use the one which you have configured.

LVGL install - https://github.com/de-dh/ESP32-Cheap-Yellow-Display-Micropython-LVGL?tab=readme-ov-file 

### ON FIRST USE/Connect to 192.168.4.1:
You will be prompted to connect to Access Point 192.168.4.1 on boot screen if the device does not find or recognise any known networks.
- 1.) Go to any smart device i.e. Phone and connect to the WiFi ssid "XPager" with the password "xpager1234"
- 2.) Go to your favourite browser and enter 192.168.4.1 into the search bar. It may take a while to load.
- 3.) Select desired WiFi, and enter creditentials.
- 4.) Wait for it to connect
- 5.) Congrats! You have connected 𝕏Pager to the internet!

If you desire to skip the wifi connection, simply press "SKIP WIFI" during the boot phase. You can always reconnect by restarting the device in Settings.

### Sending Messages
To send messages, simply go to the "MESSAGES" tab, and press the button "New Message". Input your message and press send.

### Changing Frequency
To change frequency, go to "SETTINGS" tab and use the arrows to manipulate the current frequency. After doing so, 𝕏Pager requires a restart for frequency changes to take effect.

### Changing Timezones
To change the UTC timezone, go to "SETTINGS" and scroll to the bottom, where you will see a UTC selector. Change it to the desired UTC timezone and a restart is not required.


# Planned Features (In Future)
- Switch to Lilygo T-HMI for more PSRAM and RAM.
- GUI switchup: To [Garmin Aviation style UI](chrome-extension://efaidnbmnnnibpcajpcglclefindmkaj/https://static.garmin.com/pumac/190-02955-01_a.pdf)
- Frequency STBY modes like in Aviation 
- ESPNOW LoRa Capability mode switching with extendable antenna
- LoRa and Internet Protocol (ECAPS) mode switching
- Low definition GPS Map and Database in SD
- Custom 18650 Charging PCB
