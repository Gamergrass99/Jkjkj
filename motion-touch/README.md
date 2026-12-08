# Motion Touch

[Phone sender APK](apks/motion-sender.apk) · [Game device receiver APK](apks/motion-receiver.apk)

1. Install both APKs and connect the devices to the same Wi-Fi. Open **Motion Touch Receiver** on the game device and enable **Wireless debugging** in Developer options.
2. On the controller, tap **Find receiver** and select the game device. For first-time pairing, open **Pair device with pairing code** on the game device and enter the six-digit code on the controller.
3. Tap **Launch receiver**. Open the game on the receiver, then tap **Start** on the controller. Aim, tap **Recenter**, and adjust **Sensitivity** as needed.

If discovery is unavailable, use **Manual setup**. Use the pairing popup's port to pair and the main Wireless debugging screen's port to launch. On Fire TV, enable ADB debugging and use connection port **5555**. The default gameplay port is **4210**.

Gameplay uses local UDP on a trusted network. After a receiver reboot, use **Find receiver** and **Launch receiver** again.

Build with JDK 17 and Android SDK 34.

```sh
./gradlew :sender:assembleDebug :receiver:assembleRelease
```
