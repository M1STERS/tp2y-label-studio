# Frida No-Root Guide for XLife Pro

This path instruments a copy of the APK with Frida Gadget. It does not require
root, but the APK must be rebuilt and re-signed.

Local APK:

```text
XLife+Pro_3.17.2_APKPure.apk
```

## What To Expect

- You cannot attach to the original installed app without root.
- You will install a patched copy of XLife Pro.
- Android will reject installing the patched APK over the original because the
  signature is different. Uninstall the original first if needed.
- If the app has signature/tamper checks, the patched app may crash. If that
  happens, use JADX to patch the check or switch to an emulator/rooted test
  phone.

## 1. Prerequisites

Install these:

- Android Platform Tools, for `adb`
- Java JDK 17 or newer
- Python 3

Check:

```powershell
adb devices
java -version
py --version
```

## 2. Install Frida And Objection

Use your normal Python, not necessarily the project venv:

```powershell
py -m pip install --upgrade frida-tools objection
frida --version
objection version
```

Frida's official docs install CLI tools with `pip install frida-tools`.

## 3. Patch The APK Automatically

From the project root:

```powershell
objection patchapk --source .\XLife+Pro_3.17.2_APKPure.apk
```

### If Objection Says `Unable to find aapt`

Install Android SDK Build-Tools. `aapt.exe` lives inside Build-Tools, not
Platform-Tools.

Fastest path with Android Studio:

1. Install Android Studio from the official Android developer site.
2. Open Android Studio.
3. Go to `More Actions` -> `SDK Manager`.
4. Open `SDK Tools`.
5. Enable:
   - `Android SDK Build-Tools`
   - `Android SDK Command-line Tools`
   - `Android SDK Platform-Tools`
6. Apply.

Default Windows SDK location:

```text
C:\Users\<you>\AppData\Local\Android\Sdk
```

Then find `aapt.exe`:

```powershell
Get-ChildItem "$env:LOCALAPPDATA\Android\Sdk\build-tools" -Recurse -Filter aapt.exe
```

Add the newest build-tools folder to the current PowerShell session, adjusting
the version:

```powershell
$env:Path += ";$env:LOCALAPPDATA\Android\Sdk\build-tools\36.0.0"
aapt version
```

Then rerun:

```powershell
objection patchapk --source .\XLife+Pro_3.17.2_APKPure.apk
```

To make it permanent, add the build-tools folder to your Windows user `Path`.

### If Objection Says `Unable to find apktool`

Apktool needs Java and two files on Windows:

- `apktool.bat`
- `apktool.jar`

Recommended local install path:

```text
C:\Android\apktool
```

Create the folder:

```powershell
New-Item -ItemType Directory -Force C:\Android\apktool
```

Download the Windows wrapper as `apktool.bat`:

```powershell
Invoke-WebRequest `
  -Uri "https://raw.githubusercontent.com/iBotPeaches/Apktool/master/scripts/windows/apktool.bat" `
  -OutFile "C:\Android\apktool\apktool.bat"
```

Download the latest Apktool jar from:

```text
https://apktool.org/docs/install/
```

Rename it to:

```text
apktool.jar
```

and place it here:

```text
C:\Android\apktool\apktool.jar
```

Temporarily add Apktool to the current PowerShell session:

```powershell
$env:Path += ";C:\Android\apktool"
apktool --version
```

Then rerun:

```powershell
objection patchapk --source .\XLife+Pro_3.17.2_APKPure.apk
```

To make it permanent, add `C:\Android\apktool` to your Windows user `Path`.

Typical output creates a patched APK in the current directory or a temporary
objection output folder. Look for a file with `objection` or `patched` in the
name.

If Objection asks for architecture and your phone is modern Android, choose:

```text
arm64-v8a
```

Confirm phone ABI:

```powershell
adb shell getprop ro.product.cpu.abi
```

## 4. Install The Patched APK

Find the original package name:

```powershell
adb shell pm list packages | findstr /i xlife
```

If the original is installed, uninstall it:

```powershell
adb uninstall <package.name>
```

Install the patched APK:

```powershell
adb install .\<patched-apk-name>.apk
```

If Android says the install is blocked by Play Protect or unknown sources, allow
installation for this debugging session.

## 5. Run XLife Pro And Attach

Launch the patched app from the phone.

In PowerShell:

```powershell
frida-ps -Uai
```

Look for either:

```text
Gadget
XLife Pro
<package.name>
```

Attach with the BLE logger:

```powershell
frida -U -n Gadget -l .\tools\frida_ble_logger.js
```

If the process is shown by package/name instead:

```powershell
frida -U -n "<visible process name>" -l .\tools\frida_ble_logger.js
```

Now in the app:

1. Connect to `TP2-Y`.
2. Print the smallest possible test.
3. Copy every line containing:

```text
0000ff02-0000-1000-8000-00805f9b34fb
```

Also keep nearby `setValue` lines.

## 5.1 If `Gadget` Does Not Appear

If this command:

```powershell
frida-ps -U
```

shows `XLife Pro` but not `Gadget`, then one of these is true:

- the original APK is installed, not the patched APK;
- the patched APK installed, but Frida Gadget is not being loaded;
- the app crashed/restarted before Gadget initialized.

Find patched APK candidates:

```powershell
Get-ChildItem -Recurse -Filter *.apk | Select-Object FullName,Length,LastWriteTime
```

Uninstall the current app:

```powershell
adb uninstall com.yoyinprintera4.app
```

Install the patched APK explicitly:

```powershell
adb install .\<patched-apk-name>.apk
```

Clear old app state and launch:

```powershell
adb shell pm clear com.yoyinprintera4.app
adb shell monkey -p com.yoyinprintera4.app 1
```

Check for Gadget:

```powershell
frida-ps -U | findstr /i Gadget
```

If it still does not appear, inspect logs:

```powershell
adb logcat -d | findstr /i "frida gadget objection"
```

Also inspect whether the installed APK contains Gadget:

```powershell
adb shell pm path com.yoyinprintera4.app
```

Then pull that APK path and inspect it locally if needed.

## 6. If The App Freezes On Launch

Gadget may be waiting for Frida to attach. Run:

```powershell
frida-ps -Uai
frida -U -n Gadget -l .\tools\frida_ble_logger.js
```

After attach, the app should continue.

## 7. If Objection Fails

Common causes:

- Java is missing.
- APKTool is missing or incompatible.
- The APK uses a packaging feature Objection cannot decode.
- The app is split APK/APKS instead of a single APK.

Next fallback is manual patching:

1. Decode with APKTool.
2. Add `libgadget.so` and `libgadget.config.so` to `lib/arm64-v8a`.
3. Patch `Application.onCreate()` or main activity smali to call:

```java
System.loadLibrary("gadget");
```

4. Rebuild.
5. Zipalign.
6. Sign.
7. Install.

Do this only if the automatic patch fails; it is more mechanical but much easier
to make one typo in smali.

### Manual Patch Attempt That Crashed

Objection produced an APK without `libfrida-gadget.so`, so the working manual
patch is:

1. Decode:

```powershell
java -Xmx4g -jar C:\Android\apktool\apktool.jar d .\XLife+Pro_3.17.2_APKPure.apk -o .\build\xlife-apktool -f
```

2. Patch:

```text
build\xlife-apktool\smali\com\yoyinprintera4\app\StarApp.smali
```

Add:

```smali
.method static constructor <clinit>()V
    .locals 1

    const-string v0, "frida-gadget"

    invoke-static {v0}, Ljava/lang/System;->loadLibrary(Ljava/lang/String;)V

    return-void
.end method
```

3. Copy Gadget:

```powershell
Copy-Item `
  -LiteralPath C:\Users\<you>\.objection\android\arm64-v8a\libfrida-gadget.so `
  -Destination .\build\xlife-apktool\lib\arm64-v8a\libfrida-gadget.so `
  -Force
```

4. Rebuild:

```powershell
java -Xmx4g -jar C:\Android\apktool\apktool.jar b .\build\xlife-apktool -o .\build\xlife-frida-unsigned.apk
```

5. Zipalign:

```powershell
& $env:LOCALAPPDATA\Android\Sdk\build-tools\37.0.0\zipalign.exe -p -f 4 `
  .\build\xlife-frida-unsigned.apk `
  .\build\xlife-frida-aligned.apk
```

6. Create debug keystore once:

```powershell
& 'C:\Program Files\Java\jdk-26.0.1\bin\keytool.exe' `
  -genkeypair -v `
  -keystore .\build\debug.keystore `
  -storepass android `
  -keypass android `
  -alias androiddebugkey `
  -keyalg RSA `
  -keysize 2048 `
  -validity 10000 `
  -dname "CN=Android Debug,O=Android,C=US"
```

7. Sign:

```powershell
& $env:LOCALAPPDATA\Android\Sdk\build-tools\37.0.0\apksigner.bat sign `
  --ks .\build\debug.keystore `
  --ks-pass pass:android `
  --key-pass pass:android `
  --out .\build\xlife-frida-signed.apk `
  .\build\xlife-frida-aligned.apk
```

8. Verify:

```powershell
& $env:LOCALAPPDATA\Android\Sdk\build-tools\37.0.0\apksigner.bat verify --verbose .\build\xlife-frida-signed.apk
```

The resulting APK is:

```text
build\xlife-frida-signed.apk
```

If Android reports:

```text
INSTALL_FAILED_MISSING_SPLIT
```

remove split declarations from `build\xlife-apktool\AndroidManifest.xml`:

- delete `android:requiredSplitTypes`
- delete `android:splitTypes`
- delete `<meta-data android:name="com.android.vending.splits" ... />`
- delete `<meta-data android:name="com.android.vending.derived.apk.id" ... />`

Then rebuild/sign again. In this repo the fixed APK is:

```text
build\xlife-frida-nosplit-signed.apk
```

If that APK installs but crashes immediately, set this on the `<application>`
element:

```xml
android:extractNativeLibs="true"
```

Then rebuild/sign again. In this repo that variant is:

```text
build\xlife-frida-extract-signed.apk
```

On this phone that variant still crashed. The relevant logcat line was:

```text
Failed to open dex file ... base.apk: Invalid or truncated dex file
```

That means rebuilding smali with apktool changed at least one original DEX. For
this app, prefer the preserve-DEX patch below.

### Preserve-DEX Patch Used In This Repo

This keeps `classes.dex` through `classes6.dex` byte-for-byte from the original
APK, adds a tiny `classes7.dex` wrapper, and points the manifest to that wrapper.

Final APK created:

```text
build\xlife-frida-preserved-signed.apk
```

It contains:

```text
classes.dex ... classes6.dex   original app DEX files
classes7.dex                   FridaStarApp wrapper
lib/arm64-v8a/libfrida-gadget.so
lib/arm64-v8a/libfrida-gadget.config.so
```

Install and launch:

```powershell
adb uninstall com.yoyinprintera4.app
adb install .\build\xlife-frida-preserved-signed.apk
adb shell pm clear com.yoyinprintera4.app
adb shell monkey -p com.yoyinprintera4.app 1
```

Check whether the wrapper loaded Gadget:

```powershell
adb logcat -d | findstr /i "TP2YFrida frida gadget AndroidRuntime FATAL"
```

Check whether Frida sees Gadget:

```powershell
frida-ps -Uai | findstr /i "Gadget yoyin xlife"
```

If `Gadget` appears, attach:

```powershell
frida -U -n Gadget -l .\tools\frida_ble_logger.js
```

If only the app process appears, try:

```powershell
frida -U -n "XLife Pro" -l .\tools\frida_ble_logger.js
```

## Useful Links

- Frida Android docs: https://frida.re/docs/android/
- Frida Gadget docs: https://frida.re/docs/gadget/
- Frida installation docs: https://frida.re/docs/installation/
