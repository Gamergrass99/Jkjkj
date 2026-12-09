# OpenWii for Android

This wrapper runs Patrick Sun’s [OpenWii](https://github.com/pattssun/OpenWii)
inside an immersive, hardware-accelerated Android WebView. The OpenWii source
and assets from upstream revision
`9a01d7350047fe997caa59f7b634e062e9e65c5b` retain their original licence and attribution. The embedded
Node.js Mobile runtime and npm dependencies have their own licences.

## Play

1. Sideload the APK on an Android 7.0+ ARM64 or ARMv7 device. Android TV and
   Fire TV need a WebView with functioning WebGL 2. On TVs, use the D-pad to
   select a game or point with a paired phone.
2. Connect the host and the controller phones to the same Wi-Fi network or
   hotspot. A host phone can also provide the hotspot. The network must
   allow devices to reach each other. Keep OpenWii open on the host.
3. Scan the QR code in the launcher with each controller phone. Open the
   HTTPS page in the phone's browser and tap **Enable motion sensors**.
   The QR may take a few seconds to refresh when the host changes networks.

Internet service is optional. Gameplay assets, the motion relay and the QR
generator are on the host. The launcher also accepts touch or keyboard input.
Individual games' mouse and keyboard fallbacks are unchanged. The Android
launcher also lists the five experimental games that upstream hides from
its standard menu.

OpenWii creates a private certificate authority on each installation.
Some browsers allow you to continue through the initial HTTPS warning.
If the browser blocks motion sensors or WebSockets after that, download
the host's public certificate at `https://HOST_IP:8443/api/android-ca.crt`
and install it as a trusted CA on the controller phone. On iOS, also enable
full trust in Certificate Trust Settings. The certificate should come from
your own OpenWii host. If the browser blocks even the download, use a browser
or device that can open the URL and transfer the public certificate. The same
certificate works after a Wi-Fi IP change. An app data reset creates a new
certificate. Remove the old CA from controller devices when you stop using it.

## Build on Linux x86_64

Requires JDK 17+, Node.js 22+, Gradle 8.9, Android SDK platform 35,
build-tools 34.0.0 and NDK 27.2.12479018. Set `ANDROID_HOME` to the SDK.

Download and extract the Android archive from
[Node.js Mobile v18.20.4](https://github.com/nodejs-mobile/nodejs-mobile/releases/tag/v18.20.4).
Its SHA-256 is `bd7321eaa1a7602fbe0bb87302df2d79d87835cf4363fbdd17c350dbb485c2af`.

From the directory containing OpenWii's `package.json`:

```sh
npm ci --omit=dev
gradle -p android :app:assembleRelease -PnodeDistribution=/absolute/path/to/node-mobile
```

The APK is generated at `android/app/build/outputs/apk/release/app-release.apk`.
The build uses the local Android debug signing configuration for sideloading.
Keep the signing key to install later APKs over a previous build. The upstream
Node.js Mobile binaries use 4 KB ELF alignment, so devices enforcing 16 KB
page alignment need Android's compatibility mode or a rebuilt Node runtime.

The branch stores the upstream stadium GLB in pieces to fit the GitHub
source upload limit. The Android build joins them and checks the SHA-256
before packaging the original file. For desktop Node development, restore
it from the OpenWii source directory:

```sh
cat android/asset-parts/stadium-source.glb.part-* > assets/mario-kart/stadium-source.glb
```

## N64 channel (experimental)

The Android build downloads a pinned EmulatorJS 4.2.3 runtime and non-threaded Mupen64Plus-Next core into its generated assets. No ROMs are shipped. Select a local .z64, .n64 or .v64 file (up to 64 MiB) using Android's document picker. The selected ROM is read locally through a blob URL. Gameplay is intended to work without internet; upstream may attempt a version check. Pair a phone using the existing QR before entering Nintendo 64. Hold the phone sideways with the screen facing mostly up, then recenter with the host button or remote minus and hold it level until ready. N64 steering uses the original OpenWii Kart WheelInput calibration and filter. Use the host’s Tilt sensitivity slider to adjust steering response. For Mario Kart 64, remote 2 accelerates (N64 A), 1 brakes (N64 B), Wii A drifts (N64 R), Wii B uses items (N64 Z), and + sends Start. The D-pad maps to the N64 D-pad. Each paired phone controls its assigned N64 port (P1–P4), with independent tilt calibration. In Mario Kart 64, pick a multiplayer mode on the shared host screen. The emulator uses a version-pinned internal input API; verify on actual devices before relying on it.

For the Node.js web version, run these commands from `openwii/`:

```sh
npm ci
bash android/fetch-n64.sh games/n64/data
npm start
```

Open the HTTPS launcher URL printed by the server and choose Nintendo 64. Pair phones via the launcher QR on the same local network.
 Do not commit generated runtime data. Run motion tests with `node --test games/n64/logic.test.mjs` (Node 22).

Third-party runtime and source: https://github.com/EmulatorJS/EmulatorJS/tree/v4.2.3 ; core source: https://github.com/libretro/mupen64plus-libretro-nx ; RetroArch WebAssembly build tooling: https://github.com/EmulatorJS/build ; preserve upstream licenses and provide corresponding source when redistributing the generated APK.

On the Node.js host, copy your ROMs into `openwii/roms/n64/` and open the launcher using the localhost URL. In Nintendo 64, choose a file from **ROM folder**. Use **Refresh list** after copying new files. This folder is gitignored, and the server only serves it to the local host.

For phone-only N64 setup, use Player 1's OpenWii pointer or D-pad and press **A** on a ROM tile. The phone switches to wheel controls when the ROM starts. Copy ROMs to the folder first so the host does not need to open the system file picker.

## N64 Android release

The current and classic APKs share an app ID. The classic build uses the
renderer settings that preceded the Mario Kart 64 menu workaround. Build
it by adding `-PclassicN64` to the Gradle command. Use the same signing key
for both APKs to switch variants without losing app data.

Import each ROM once from the Android document picker on the N64 screen.
OpenWii keeps a copy in app-private storage and lists it on subsequent
launches. Clearing app data or uninstalling removes saved ROMs.

The launcher displays the HTTPS controller address beside the QR pairing
controls. Type it on a phone on the same Wi-Fi or hotspot. In N64, use
**Xbox 360 layout** to switch from the Wii remote to a left touch stick,
D-pad and face buttons. **Wii layout** switches back to tilt steering.
