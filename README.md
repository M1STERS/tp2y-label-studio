# TP2-Y Label Studio

Windows/Python tools and a local web UI for TP2-Y Bluetooth thermal label
printers.

Confirmed device:

- Bluetooth name: `TP2-Y`
- Default address used during development: `03:25:2A:F3:83:41`
- Working print transport: Bluetooth Classic/RFCOMM
- Experimental status/config transport: BLE GATT

## Install

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Local Label Designer

Start the local web app:

```powershell
.\.venv\Scripts\python.exe .\src\tp2y_cli.py gui
```

Open:

```text
http://127.0.0.1:8765
```

The UI can:

- scan paired Windows Bluetooth devices and select a printer;
- design labels on a 384-dot canvas;
- add and drag images;
- add text boxes with selectable fonts;
- add lines, rectangles, rounded rectangles, circles, ellipses and arrows;
- print directly over RFCOMM.
- print a batch from a one-item-per-line list, pausing 5 seconds by default
  between labels so each one can be cut.
- preview batch items with previous/next controls; label height grows
  automatically when wrapped text needs more vertical space.

## CLI Examples

Print plain text:

```powershell
.\.venv\Scripts\python.exe .\src\tp2y_cli.py classic-text "HELLO TP2Y" --debug
```

Print a label:

```powershell
.\.venv\Scripts\python.exe .\src\tp2y_cli.py classic-text "SALE" --label-shape rounded --label-height 140 --debug
```

Print a UTF-8 list (one label per non-empty line):

```powershell
.\.venv\Scripts\python.exe .\src\tp2y_cli.py classic-batch .\labels.txt --pause 5 --label-shape rounded --label-height 140 --debug
```

Use `-` instead of the filename to read the list from standard input. The
RFCOMM connection remains open for the complete batch, and `--pause` is only
applied between labels.

If RFCOMM channel 1 does not connect, try `--channel 2` or `--channel 3`.

## BLE GATT Utilities

BLE status/services are available for experimentation:

```powershell
.\.venv\Scripts\python.exe .\src\tp2y_cli.py scan
.\.venv\Scripts\python.exe .\src\tp2y_cli.py services
.\.venv\Scripts\python.exe .\src\tp2y_cli.py status --debug
.\.venv\Scripts\python.exe .\src\tp2y_cli.py print-test --debug
```

In current testing, the working print path is Bluetooth Classic/RFCOMM, while
BLE GATT is useful for discovery and protocol experiments.

## Development

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t .
```
