# Motion Touch

[Phone sender APK](apks/motion-sender.apk) · [Fire TV receiver APK](apks/motion-receiver.apk)

Build both debug APKs with JDK 17 and Android SDK 34.

```sh
./gradlew :sender:assembleDebug :receiver:assembleDebug
```

## Setup

Enable ADB debugging on the Fire TV, put both devices on the same Wi-Fi or hotspot, and replace the IP below. Accept the ADB prompt on the TV. Install the sender APK on the phone.

```sh
TV=192.168.1.25
adb connect "$TV:5555"
adb -s "$TV:5555" install -r motion-receiver.apk
adb -s "$TV:5555" shell 'export CLASSPATH=$(pm path dev.motion.receiver | cut -d: -f2); app_process /system/bin dev.motion.receiver.ShellMain --probe'
adb -s "$TV:5555" shell -T 'export CLASSPATH=$(pm path dev.motion.receiver | cut -d: -f2); nohup app_process /system/bin dev.motion.receiver.ShellMain 4210 </dev/null >/data/local/tmp/motion-touch.log 2>&1 &'
adb -s "$TV:5555" shell cat /data/local/tmp/motion-touch.log
adb disconnect "$TV:5555"
```

Run the probe on a screen where a short center swipe is safe. Continue once it prints `Touch probe accepted`. The receiver log should say `Listening on UDP 4210`. Use the same IP and UDP port in the sender. Open the game, tap **Start**, point the back of the phone at the center of the TV, and tap **Recenter**. Disable **Automatic slicing** to use **Hold to slice**.

The shell listener runs independently of the ADB connection. Repeat its launch command after a Fire TV reboot. Use a trusted LAN because the UDP stream is unauthenticated. The phone stays awake while the controller is open.
