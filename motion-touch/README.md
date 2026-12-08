# Motion Touch

[Phone sender APK](apks/motion-sender.apk) · [Game device receiver APK](apks/motion-receiver.apk)

1. Install both APKs and put the devices on the same Wi-Fi. On the game device, open **Motion Touch Receiver**.
2. Enable **Developer options → Wireless debugging** on the game device. If Developer options is hidden, tap **Build number** seven times in Settings. On Fire TV, enable **ADB debugging**.
3. On the controller phone, enter the receiver IPv4 address and UDP port (default **4210**). Open **Receiver setup**.
4. For Android 11+ Wireless debugging, open **Pair device with pairing code** on the receiver. Enter its pairing port and code in the controller app and tap **Pair**. On Fire TV, leave the pairing fields empty.
5. In the controller app, enter the port shown on the receiver's main Wireless debugging screen, or **5555** on Fire TV. Return to the receiver app, tap **Test touch** on the controller, then tap **Launch receiver** once the touch probe is accepted. Approve any system ADB authorization prompt on the receiver.
6. Open the game and tap **Start** on the controller. Point the back of the phone at the target and tap **Recenter**. Adjust **Sensitivity** live. Turn off **Automatic slicing** to use **Hold to slice**.

Android still requires you to enable debugging and authorize pairing. The apps handle the ADB connection and commands. Gameplay uses local UDP on a trusted network. After the receiver reboots, reopen setup with its current ADB port and tap **Launch receiver** again. Pair again if Android has forgotten the controller.

Build both APKs with JDK 17 and Android SDK 34.

```sh
./gradlew :sender:assembleDebug :receiver:assembleDebug
```
