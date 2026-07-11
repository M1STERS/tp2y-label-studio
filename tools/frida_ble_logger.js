/*
 * Frida hook for logging printer writes from Android apps.
 *
 * Usage with Gadget:
 *   frida -U -n Gadget -l tools/frida_ble_logger.js
 *
 * The script hooks Android BLE writes, common app BLE manager methods, and a
 * filtered OutputStream fallback for classic/Binder-adjacent paths.
 */

const TP2Y_WRITE_UUID = "0000ff02-0000-1000-8000-00805f9b34fb";
let captureDir = null;
let captureIndex = 0;

function bytesToHex(bytes, limit) {
  if (!bytes) {
    return "";
  }
  const max = limit || bytes.length;
  const out = [];
  for (let i = 0; i < bytes.length && i < max; i++) {
    const value = bytes[i] & 0xff;
    out.push(("0" + value.toString(16)).slice(-2));
  }
  if (bytes.length > max) {
    out.push("...(" + bytes.length + " bytes)");
  }
  return out.join(" ");
}

function javaBytesToJs(value) {
  if (!value) {
    return null;
  }
  try {
    return Java.array("byte", value);
  } catch (_) {
    return value;
  }
}

function looksLikeTp2y(bytes) {
  if (!bytes || bytes.length < 6) {
    return false;
  }
  const first = bytes[0] & 0xff;
  const last = bytes[bytes.length - 1] & 0xff;
  if (first === 0x64 || last === 0x9b) {
    return true;
  }
  for (let i = 0; i < bytes.length - 5; i++) {
    if ((bytes[i] & 0xff) === 0x64 && (bytes[i + 1] & 0xff) <= 0x90) {
      return true;
    }
  }
  return false;
}

function logBytes(label, bytes, extra) {
  const suffix = extra ? " " + extra : "";
  console.log("[" + label + "] len=" + (bytes ? bytes.length : 0) + suffix + " data=" + bytesToHex(bytes, 256));
}

function getCaptureDir() {
  if (captureDir !== null) {
    return captureDir;
  }
  try {
    const ActivityThread = Java.use("android.app.ActivityThread");
    const app = ActivityThread.currentApplication();
    if (!app) {
      captureDir = "";
      return captureDir;
    }
    const dir = app.getExternalFilesDir(null);
    captureDir = dir ? dir.getAbsolutePath().toString() : "";
    console.log("[capture-dir] " + captureDir);
    return captureDir;
  } catch (error) {
    console.log("[capture-dir error] " + error);
    captureDir = "";
    return captureDir;
  }
}

function writeCapture(bytes, label) {
  const dir = getCaptureDir();
  if (!dir || !bytes || bytes.length === 0) {
    return;
  }
  try {
    const FileOutputStream = Java.use("java.io.FileOutputStream");
    const path =
      dir +
      "/tp2y-capture-" +
      (captureIndex < 10 ? "0" : "") +
      captureIndex +
      "-" +
      label.replace(/[^A-Za-z0-9_.-]/g, "_") +
      ".bin";
    captureIndex += 1;
    const out = FileOutputStream.$new(path);
    out.write(Java.array("byte", bytes));
    out.close();
    console.log("[capture-file] " + path + " len=" + bytes.length);
  } catch (error) {
    console.log("[capture-file error] " + error);
  }
}

function shortStack() {
  try {
    const Log = Java.use("android.util.Log");
    const Throwable = Java.use("java.lang.Throwable");
    return Log.getStackTraceString(Throwable.$new()).split("\n").slice(2, 9).join(" | ");
  } catch (_) {
    return "";
  }
}

function hookByteArrayMethod(className, methodName, label) {
  try {
    const klass = Java.use(className);
    if (!klass[methodName]) {
      console.log("[skip] " + className + "." + methodName + ": no such method");
      return;
    }
    klass[methodName].overloads.forEach(function (overload) {
      const argTypes = overload.argumentTypes.map(function (type) {
        return type.className;
      });
      const byteArrayIndex = argTypes.indexOf("[B");
      if (byteArrayIndex === -1) {
        return;
      }
      overload.implementation = function () {
        const args = Array.prototype.slice.call(arguments);
        const bytes = javaBytesToJs(args[byteArrayIndex]);
        logBytes(label, bytes, "args=" + argTypes.join(","));
        return overload.call.apply(overload, [this].concat(args));
      };
    });
    console.log("[hooked] " + className + "." + methodName);
  } catch (error) {
    console.log("[skip] " + className + "." + methodName + ": " + error);
  }
}

function hookBluetoothGatt() {
  const BluetoothGatt = Java.use("android.bluetooth.BluetoothGatt");
  const BluetoothGattCharacteristic = Java.use("android.bluetooth.BluetoothGattCharacteristic");
  const BluetoothGattDescriptor = Java.use("android.bluetooth.BluetoothGattDescriptor");

  try {
    BluetoothGattCharacteristic.setValue.overloads.forEach(function (overload) {
      const argTypes = overload.argumentTypes.map(function (type) {
        return type.className;
      });
      const byteArrayIndex = argTypes.indexOf("[B");
      if (byteArrayIndex === -1) {
        return;
      }
      overload.implementation = function () {
        const args = Array.prototype.slice.call(arguments);
        const uuid = this.getUuid() ? this.getUuid().toString() : "<no-uuid>";
        const bytes = javaBytesToJs(args[byteArrayIndex]);
        logBytes("BluetoothGattCharacteristic.setValue", bytes, "uuid=" + uuid + " args=" + argTypes.join(","));
        return overload.call.apply(overload, [this].concat(args));
      };
    });
    console.log("[hooked] BluetoothGattCharacteristic.setValue overloads");
  } catch (error) {
    console.log("[skip] BluetoothGattCharacteristic.setValue: " + error);
  }

  try {
    BluetoothGattDescriptor.setValue.overloads.forEach(function (overload) {
      const argTypes = overload.argumentTypes.map(function (type) {
        return type.className;
      });
      const byteArrayIndex = argTypes.indexOf("[B");
      if (byteArrayIndex === -1) {
        return;
      }
      overload.implementation = function () {
        const args = Array.prototype.slice.call(arguments);
        const uuid = this.getUuid() ? this.getUuid().toString() : "<no-uuid>";
        const bytes = javaBytesToJs(args[byteArrayIndex]);
        logBytes("BluetoothGattDescriptor.setValue", bytes, "uuid=" + uuid + " args=" + argTypes.join(","));
        return overload.call.apply(overload, [this].concat(args));
      };
    });
    console.log("[hooked] BluetoothGattDescriptor.setValue overloads");
  } catch (error) {
    console.log("[skip] BluetoothGattDescriptor.setValue: " + error);
  }

  try {
    BluetoothGatt.writeCharacteristic.overloads.forEach(function (overload) {
      const argTypes = overload.argumentTypes.map(function (type) {
        return type.className;
      });
      overload.implementation = function () {
        const args = Array.prototype.slice.call(arguments);
        const characteristic = args[0];
        const uuid = characteristic && characteristic.getUuid() ? characteristic.getUuid().toString() : "<no-uuid>";
        let bytes = null;
        let writeType = "";
        const byteArrayIndex = argTypes.indexOf("[B");
        if (byteArrayIndex !== -1) {
          bytes = javaBytesToJs(args[byteArrayIndex]);
          writeType = argTypes.length > 2 ? " writeType=" + args[2] : "";
        } else if (characteristic) {
          bytes = javaBytesToJs(characteristic.getValue());
          try {
            writeType = " writeType=" + characteristic.getWriteType();
          } catch (_) {}
        }
        logBytes("BluetoothGatt.writeCharacteristic", bytes, "uuid=" + uuid + writeType + " args=" + argTypes.join(","));
        if (uuid.toLowerCase() === TP2Y_WRITE_UUID) {
          console.log("[TP2Y FF02 STACK] " + shortStack());
        }
        return overload.call.apply(overload, [this].concat(args));
      };
    });
    console.log("[hooked] BluetoothGatt.writeCharacteristic overloads");
  } catch (error) {
    console.log("[skip] BluetoothGatt.writeCharacteristic: " + error);
  }

  try {
    BluetoothGatt.writeDescriptor.overloads.forEach(function (overload) {
      overload.implementation = function () {
        const args = Array.prototype.slice.call(arguments);
        const descriptor = args[0];
        const uuid = descriptor && descriptor.getUuid() ? descriptor.getUuid().toString() : "<no-uuid>";
        let bytes = null;
        const byteArrayIndex = overload.argumentTypes.map(function (type) {
          return type.className;
        }).indexOf("[B");
        if (byteArrayIndex !== -1) {
          bytes = javaBytesToJs(args[byteArrayIndex]);
        } else if (descriptor) {
          bytes = javaBytesToJs(descriptor.getValue());
        }
        logBytes("BluetoothGatt.writeDescriptor", bytes, "uuid=" + uuid);
        return overload.call.apply(overload, [this].concat(args));
      };
    });
    console.log("[hooked] BluetoothGatt.writeDescriptor overloads");
  } catch (error) {
    console.log("[skip] BluetoothGatt.writeDescriptor: " + error);
  }

  ["requestMtu", "setCharacteristicNotification", "connect", "disconnect", "close"].forEach(function (methodName) {
    try {
      BluetoothGatt[methodName].overloads.forEach(function (overload) {
        overload.implementation = function () {
          const args = Array.prototype.slice.call(arguments);
          console.log("[BluetoothGatt." + methodName + "] args=" + args.join(","));
          return overload.call.apply(overload, [this].concat(args));
        };
      });
      console.log("[hooked] BluetoothGatt." + methodName);
    } catch (error) {
      console.log("[skip] BluetoothGatt." + methodName + ": " + error);
    }
  });
}

function hookOutputStreamFallback() {
  try {
    const OutputStream = Java.use("java.io.OutputStream");

    const writeBytes = OutputStream.write.overload("[B");
    writeBytes.implementation = function (value) {
      const bytes = javaBytesToJs(value);
      if (looksLikeTp2y(bytes)) {
        logBytes("OutputStream.write(byte[])", bytes, "stack=" + shortStack());
        writeCapture(bytes, "OutputStream_write_bytes");
      }
      return writeBytes.call(this, value);
    };

    const writeBytesOffset = OutputStream.write.overload("[B", "int", "int");
    writeBytesOffset.implementation = function (value, offset, count) {
      const all = javaBytesToJs(value);
      let slice = all;
      try {
        slice = all.slice(offset, offset + count);
      } catch (_) {}
      if (looksLikeTp2y(slice)) {
        logBytes("OutputStream.write(byte[],off,len)", slice, "off=" + offset + " count=" + count + " stack=" + shortStack());
        writeCapture(slice, "OutputStream_write_bytes_off_len");
      }
      return writeBytesOffset.call(this, value, offset, count);
    };

    console.log("[hooked] java.io.OutputStream.write filtered fallback");
  } catch (error) {
    console.log("[skip] OutputStream fallback: " + error);
  }
}

function hookBluetoothSocket() {
  try {
    const BluetoothDevice = Java.use("android.bluetooth.BluetoothDevice");
    const BluetoothSocket = Java.use("android.bluetooth.BluetoothSocket");

    [
      "createRfcommSocketToServiceRecord",
      "createInsecureRfcommSocketToServiceRecord",
      "createL2capChannel",
      "createInsecureL2capChannel",
    ].forEach(function (methodName) {
      try {
        BluetoothDevice[methodName].overloads.forEach(function (overload) {
          overload.implementation = function () {
            const args = Array.prototype.slice.call(arguments);
            const name = this.getName ? this.getName() : "<no-name>";
            const address = this.getAddress ? this.getAddress() : "<no-address>";
            console.log("[BluetoothDevice." + methodName + "] name=" + name + " address=" + address + " args=" + args.join(","));
            return overload.call.apply(overload, [this].concat(args));
          };
        });
        console.log("[hooked] BluetoothDevice." + methodName);
      } catch (error) {
        console.log("[skip] BluetoothDevice." + methodName + ": " + error);
      }
    });

    ["connect", "close"].forEach(function (methodName) {
      try {
        BluetoothSocket[methodName].overloads.forEach(function (overload) {
          overload.implementation = function () {
            console.log("[BluetoothSocket." + methodName + "] socket=" + this.toString() + " stack=" + shortStack());
            return overload.call.apply(overload, [this].concat(Array.prototype.slice.call(arguments)));
          };
        });
        console.log("[hooked] BluetoothSocket." + methodName);
      } catch (error) {
        console.log("[skip] BluetoothSocket." + methodName + ": " + error);
      }
    });

    try {
      BluetoothSocket.getOutputStream.overloads.forEach(function (overload) {
        overload.implementation = function () {
          const stream = overload.call(this);
          console.log("[BluetoothSocket.getOutputStream] socket=" + this.toString() + " stream=" + stream.getClass().getName());
          return stream;
        };
      });
      console.log("[hooked] BluetoothSocket.getOutputStream");
    } catch (error) {
      console.log("[skip] BluetoothSocket.getOutputStream: " + error);
    }
  } catch (error) {
    console.log("[skip] BluetoothSocket hooks: " + error);
  }
}

function listLoadedPrinterClasses() {
  const matches = [];
  Java.enumerateLoadedClasses({
    onMatch: function (name) {
      const lower = name.toLowerCase();
      if (
        lower.indexOf("bluetooth") !== -1 ||
        lower.indexOf("ble") !== -1 ||
        lower.indexOf("yk") !== -1 ||
        lower.indexOf("printer") !== -1 ||
        lower.indexOf("gatt") !== -1
      ) {
        matches.push(name);
      }
    },
    onComplete: function () {
      matches.sort();
      console.log("[loaded classes interesting] count=" + matches.length);
      matches.slice(0, 250).forEach(function (name) {
        console.log("[class] " + name);
      });
      if (matches.length > 250) {
        console.log("[class] ... " + (matches.length - 250) + " more");
      }
    },
  });
}

setImmediate(function () {
  Java.perform(function () {
    console.log("[ready] installing BLE/printer logger hooks");

    hookByteArrayMethod("com.yk.helper.YKBleManager", "writeData", "YKBleManager.writeData");
    hookByteArrayMethod("com.yk.helper.YkBleDataSplitManager", "writeData", "YkBleDataSplitManager.writeData");
    hookByteArrayMethod("com.yk.common.YkDataPackage", "writeData", "YkDataPackage.writeData");
    hookByteArrayMethod("com.yk.common.YkDataPackage", "sendData", "YkDataPackage.sendData");
    hookByteArrayMethod("com.printer.PrinterManager", "writeData", "PrinterManager.writeData");
    hookByteArrayMethod("com.printer.PrinterManager", "sendData", "PrinterManager.sendData");

    hookBluetoothGatt();
    hookBluetoothSocket();
    hookOutputStreamFallback();
    listLoadedPrinterClasses();

    console.log("[ready] BLE/printer logger hooks installed; now print from the app");
  });
});
