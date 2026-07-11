# TP2-Y Reverse Notes

## Confirmed Native Framing

`cusPkgMsg(type, data)` builds:

```text
64 <type> <seq> <payload_len_le16> <payload> 00 00 00 00 9B
```

The sequence is global and masked to `0x3F`.

The same outer frame shape also appears in the captured Bluetooth Classic print
stream, but that stream uses a different command set from `cusV2PkgBtPrint`.

## First Successful Windows Print During Reverse Engineering

The first confirmed print from Windows/Python was achieved by replaying a Frida
capture over Bluetooth Classic/RFCOMM:

```powershell
.\.venv\Scripts\python.exe .\src\tp2y_cli.py replay-capture .\captures\tp2y-capture-00-OutputStream_write_bytes.bin --debug
```

The app-side stack was:

```text
java.io.OutputStream.write(byte[])
com.printer.PrinterManager.h0(SourceFile:26)
com.printer.PrinterManager$3.run(SourceFile:5)
```

This means the working print path is not the BLE GATT `FF02` characteristic path.

Captured stream summary:

```text
bytes=9974 frames=37
cmd=0x0A len=1 payload=19
cmd=0x09 len=1 payload=09
cmd=0x00 len=288 repeated raster rows/chunks
cmd=0x00 len=96 final raster chunk
cmd=0x02 len=2 payload=75 00
```

`tools/parse_capture.py` parses these streams.

The public app no longer needs this captured file for normal use; it can now
generate text, labels, images and shapes directly.

## `cusV2PkgBtPrint` Order

The native print job order is:

```text
cusV2SetPrintRegion(...)
cusV2SetMaxPrintSpeed(...)
cusV2SetPrintDensity(...)
image slices from cusV2GetNormalImgPrtDataAuto or cusV2GetImgPrintData
cusGetOneStatusWith2Byte(0, feed * 12), wrapped as command 0x00
cusV2EndTask()
```

There is no `0x80` token packet in this native print-job function.

## Region Formula

The native code uses a `0xA20` logical print area. For a 576-dot image:

```text
region_start = 1008
region_width = 576
image_offset = 0
```

This is now the default in `print-test`.

## Remaining Unknown

`cusV2GetNormImgSlice` is confirmed:

```text
cusConvertImgData(slice)
cusPkgMsg(3, converted_bitmap)
```

The normal bitmap conversion is MSB-first, black pixel when grayscale `< 128`,
with `height * ceil(width / 8)` bytes. This matches the local `normal-only`
mode.

Compressed slices are wrapped as command `0x07`:

- modify/alg2: vector payload with selector `0x0002` plus compressed bytes
- LZ4/alg3: vector payload with selector `0x0003` plus compressed bytes

## Android BLE Writer

`YKBleManager` for `UUID_CUS` uses:

- service `FF00`, write `FF02`, notify `FF01`
- only the primary notify characteristic is enabled
- `BluetoothGatt.writeCharacteristic(characteristic)` with no explicit write type
- queued full `byte[]` writes
- next write starts only after `onCharacteristicWrite(status=0)`
- optional per-packet delay supplied by the caller: `writeData(byte[] data, int delayMs)`

`YkBleDataSplitManager` overrides `writeData` and splits each command by `mMtu`.
`setCurMtu(mtu)` stores `mMtu = mtu - 3`. With the default BLE MTU 23 this is
20-byte chunks. Each chunk is then sent through the base queued write path with
response.

The local `--app-split` option uses 20-byte chunks, response writes, and no
extra delay to mimic this path.

Frida later showed that XLife Pro's actual successful print route for this
printer is `com.printer.PrinterManager` over `OutputStream`, not this BLE writer.
The BLE writer notes remain useful for status/config experiments, but they are
not the current first-print path.

The likely missing pieces are now:

- Java/Kotlin caller that loops over the print-job packets and chooses `delayMs`
- Java/Kotlin setup before calling `writeData`, especially MTU and printer mode
- token accounting: `setCurMtu()` sends `getBleTokenBytesCommand()` and
  notifications update `mCurToken`
- DataDP vector serialization used by compressed command `0x07`
- `cusConvertImgDataCompAlg2`
- `cusConvertImgDataCompAlg3`

`cusV2GetNormalImgPrtDataAuto` chooses the smallest valid representation between compressed-modify, LZ4, and normal slice.
