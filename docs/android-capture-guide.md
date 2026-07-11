# Android Capture Guide for TP2-Y

Goal: capture the exact bytes XLife Pro writes to characteristic `FF02` during a tiny real print.

Start with HCI snoop because it needs no root. If that is noisy or the log is unavailable, use the Frida hook.

## Option A: Bluetooth HCI Snoop

1. On the Android phone, enable Developer Options.
2. Enable `Bluetooth HCI snoop log`.
3. Turn Bluetooth off and on.
4. Open XLife Pro.
5. Connect to `TP2-Y`.
6. Print the smallest possible test: one short line, black bar, or tiny label.
7. Immediately collect a bugreport:

```powershell
adb devices
adb bugreport .\captures\tp2y-bugreport.zip
```

8. Open the bugreport zip and look for one of:

```text
FS\data\misc\bluetooth\logs\btsnoop_hci.log
FS\data\misc\bluetooth\logs\btsnoop_hci.log.last
btsnoop_hci.log
```

Or use the helper:

```powershell
.\.venv\Scripts\python.exe .\tools\find_btsnoop.py .\captures\tp2y-bugreport.zip --extract-to .\captures
```

If it prints no `btsnoop` candidates, the phone/OEM did not include the HCI log in the bugreport.

Other common places to check:

```powershell
adb shell ls /sdcard
adb shell ls /sdcard/Android/data
adb shell ls /data/misc/bluetooth/logs
adb shell find /sdcard -iname "*btsnoop*" -o -iname "*hci*"
```

`/data/misc/bluetooth/logs` often requires root, so permission denied there is normal.

9. Open `btsnoop_hci.log` in Wireshark.

Useful Wireshark filters:

```text
btatt
btatt.opcode == 0x12 || btatt.opcode == 0x52
btatt.uuid128 == 0000ff02-0000-1000-8000-00805f9b34fb
```

If the UUID filter does not work, find the ATT handle for `FF02` in service discovery, then filter writes to that handle.

What we need:

- every write to `FF02`, in order;
- whether writes are 20-byte chunks or larger;
- the first 10 writes before raster data;
- the last 10 writes after raster data;
- any MTU exchange value.

## Option B: Frida BLE Hook

This logs Java BLE calls before they enter Android Bluetooth.

1. Install platform tools and confirm ADB:

```powershell
adb devices
```

2. Install Frida tools on the PC:

```powershell
py -m pip install frida-tools
```

3. Find CPU ABI:

```powershell
adb shell getprop ro.product.cpu.abi
```

4. Download the matching `frida-server` for that ABI, push it, and run it:

```powershell
adb push .\frida-server /data/local/tmp/frida-server
adb shell chmod 755 /data/local/tmp/frida-server
adb shell /data/local/tmp/frida-server
```

If the phone is not rooted, Frida server may not attach to normal apps. In that case use Option A.

5. Find XLife Pro package name:

```powershell
adb shell pm list packages | findstr /i xlife
```

6. Run with the hook:

```powershell
frida -U -f <package.name> -l .\tools\frida_ble_logger.js --no-pause
```

7. In the app, connect to `TP2-Y` and print a tiny test.

What to paste back:

- all lines containing `0000ff02-0000-1000-8000-00805f9b34fb`;
- all `setValue` lines immediately before those writes;
- any write type printed by the hook.

## Why This Beats Guessing

We already matched the native frame and normal bitmap format. The missing part is likely one of:

- exact BLE chunking and MTU/token behavior;
- a setup packet sent before the print job;
- compressed `0x07` image slices chosen by the app;
- a status/token gate updated from notifications.

A real capture gives us the exact packet sequence.
