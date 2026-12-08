package org.openwii.android;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.ActivityNotFoundException;
import android.content.pm.PackageManager;
import android.net.ConnectivityManager;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebChromeClient;
import android.webkit.ValueCallback;
import android.webkit.WebViewClient;
import android.widget.TextView;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public final class MainActivity extends Activity {
    private static final String TAG = "OpenWii";
    private static final ScheduledExecutorService WORKER = Executors.newSingleThreadScheduledExecutor();
    private static volatile String origin;
    private static volatile String startupError;
    private static boolean started;

    private final Handler ui = new Handler(Looper.getMainLooper());
    private WebView web;
    private TextView status;
    private static final int PICK_ROM = 64;
    private ValueCallback<Uri[]> romPicker;

    private static native int startNode(String script, String stateDir);

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        status = new TextView(this);
        status.setGravity(Gravity.CENTER);
        status.setText("Starting OpenWii…");
        setContentView(status);
        enterFullscreen();
        startOnce(getApplicationContext());
        showGameWhenReady();
    }

    private static synchronized void startOnce(Context context) {
        if (started) return;
        started = true;
        WORKER.execute(() -> {
            try {
                File state = new File(context.getFilesDir(), "server-state");
                if (!state.isDirectory() && !state.mkdirs()) throw new IOException("Cannot create server state");
                File ready = new File(state, "ready");
                if (ready.exists() && !ready.delete()) throw new IOException("Cannot remove stale port");
                updateAddresses(context, state);
                File script = unpack(context);
                System.loadLibrary("node");
                System.loadLibrary("openwii");
                new Thread(() -> {
                    int code = startNode(script.getAbsolutePath(), state.getAbsolutePath());
                    Log.e(TAG, "Node exited with status " + code);
                    startupError = "The local server stopped. Close and reopen OpenWii.";
                }, "openwii-node").start();
                for (int attempt = 0; attempt < 300 && startupError == null; attempt++) {
                    if (ready.isFile()) {
                        int port = Integer.parseInt(readSmallFile(ready));
                        origin = "http://127.0.0.1:" + port;
                        break;
                    }
                    Thread.sleep(100);
                }
                if (origin == null) throw new IOException("Local server did not become ready");
                WORKER.scheduleWithFixedDelay(() -> {
                    try {
                        updateAddresses(context, state);
                    } catch (IOException e) {
                        Log.w(TAG, "Could not refresh LAN addresses", e);
                    }
                }, 2, 2, TimeUnit.SECONDS);
            } catch (Exception | LinkageError e) {
                Log.e(TAG, "Could not start OpenWii", e);
                startupError = "Could not start OpenWii’s local server.";
            }
        });
    }

    private static File unpack(Context context) throws IOException, PackageManager.NameNotFoundException {
        File directory = new File(context.getFilesDir(), "openwii");
        File stamp = new File(directory, ".installed");
        File script = new File(directory, "start.cjs");
        String version = Long.toString(context.getPackageManager()
                .getPackageInfo(context.getPackageName(), 0).lastUpdateTime);
        if (script.isFile() && stamp.isFile() && readSmallFile(stamp).equals(version)) return script;
        if (stamp.exists() && !stamp.delete()) throw new IOException("Cannot clear old install stamp");
        deleteTree(directory);
        if (!directory.mkdirs()) throw new IOException("Cannot create OpenWii directory");
        String prefix = directory.getCanonicalPath() + File.separator;
        try (ZipInputStream zip = new ZipInputStream(context.getAssets().open("openwii.zip"))) {
            byte[] buffer = new byte[65536];
            for (ZipEntry entry; (entry = zip.getNextEntry()) != null; ) {
                File target = new File(directory, entry.getName());
                if (!target.getCanonicalPath().startsWith(prefix)) throw new IOException("Invalid asset path");
                File parent = entry.isDirectory() ? target : target.getParentFile();
                if (!parent.isDirectory() && !parent.mkdirs()) throw new IOException("Cannot create asset directory");
                if (!entry.isDirectory()) {
                    try (FileOutputStream out = new FileOutputStream(target)) {
                        for (int count; (count = zip.read(buffer)) != -1; ) out.write(buffer, 0, count);
                    }
                }
            }
        }
        if (!script.isFile()) throw new IOException("Missing embedded server");
        writeSmallFile(stamp, version);
        return script;
    }

    private static void deleteTree(File file) throws IOException {
        File[] children = file.listFiles();
        if (children != null) {
            for (File child : children) deleteTree(child);
        }
        if (file.exists() && !file.delete()) throw new IOException("Cannot remove previous asset: " + file);
    }

    private static String readSmallFile(File file) throws IOException {
        try (FileInputStream in = new FileInputStream(file)) {
            byte[] bytes = new byte[(int) file.length()];
            int offset = 0;
            while (offset < bytes.length) {
                int count = in.read(bytes, offset, bytes.length - offset);
                if (count == -1) throw new IOException("Truncated state file");
                offset += count;
            }
            return new String(bytes, StandardCharsets.UTF_8);
        }
    }

    private static void writeSmallFile(File file, String value) throws IOException {
        File temporary = new File(file.getParentFile(), file.getName() + ".tmp");
        try (FileOutputStream out = new FileOutputStream(temporary)) {
            out.write(value.getBytes(StandardCharsets.UTF_8));
        }
        if (!temporary.renameTo(file)) throw new IOException("Cannot update state file");
    }

    private static void updateAddresses(Context context, File state) throws IOException {
        Set<String> addresses = new LinkedHashSet<>();
        ConnectivityManager connections = context.getSystemService(ConnectivityManager.class);
        for (Network network : connections.getAllNetworks()) {
            NetworkCapabilities caps = connections.getNetworkCapabilities(network);
            LinkProperties link = connections.getLinkProperties(network);
            if (caps != null && link != null && (caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
                    || caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET))) {
                link.getLinkAddresses().forEach(address -> addLanAddress(addresses, address.getAddress()));
            }
        }
        // Tethering interfaces may be absent from ConnectivityManager networks.
        for (NetworkInterface iface : Collections.list(NetworkInterface.getNetworkInterfaces())) {
            String name = iface.getName();
            if (!iface.isUp() || iface.isLoopback() || iface.isPointToPoint()
                    || name.startsWith("rmnet") || name.startsWith("ccmni")
                    || name.startsWith("tun") || name.startsWith("p2p")) continue;
            for (InetAddress address : Collections.list(iface.getInetAddresses())) {
                if (address.isSiteLocalAddress()) addLanAddress(addresses, address);
            }
        }
        File file = new File(state, "lan.txt");
        String value = String.join("\n", addresses);
        if (!file.isFile() || !readSmallFile(file).equals(value)) writeSmallFile(file, value);
    }

    private static void addLanAddress(Set<String> addresses, InetAddress address) {
        if (address instanceof Inet4Address && !address.isLoopbackAddress()
                && !address.isLinkLocalAddress() && !address.isAnyLocalAddress()) {
            addresses.add(address.getHostAddress());
        }
    }

    private void showGameWhenReady() {
        if (startupError != null) {
            status.setText(startupError);
            return;
        }
        if (origin == null) {
            ui.postDelayed(this::showGameWhenReady, 100);
            return;
        }
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(true); // Required for user-selected document URIs.
        web.getSettings().setMediaPlaybackRequiresUserGesture(false);
        web.getSettings().setUserAgentString(web.getSettings().getUserAgentString() + " OpenWiiAndroid");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                return !"http".equals(uri.getScheme()) || !"127.0.0.1".equals(uri.getHost())
                        || uri.getPort() != Uri.parse(origin).getPort();
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                             FileChooserParams params) {
                Uri page = Uri.parse(view.getUrl() == null ? "" : view.getUrl());
                if (!"http".equals(page.getScheme()) || !"127.0.0.1".equals(page.getHost())
                        || page.getPort() != Uri.parse(origin).getPort()
                        || !page.getPath().startsWith("/games/n64/")) {
                    callback.onReceiveValue(null);
                    return true;
                }
                if (romPicker != null) romPicker.onReceiveValue(null);
                romPicker = callback;
                Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("*/*");
                intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                try {
                    startActivityForResult(intent, PICK_ROM);
                } catch (ActivityNotFoundException e) {
                    romPicker = null;
                    callback.onReceiveValue(null);
                    android.widget.Toast.makeText(MainActivity.this,
                        "No document picker installed", android.widget.Toast.LENGTH_LONG).show();
                }
                return true;
            }
        });
        setContentView(web);
        web.requestFocus();
        web.loadUrl(origin + "/");
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != PICK_ROM || romPicker == null) return;
        ValueCallback<Uri[]> callback = romPicker;
        romPicker = null;
        Uri uri = result == RESULT_OK && data != null ? data.getData() : null;
        callback.onReceiveValue(uri != null && "content".equals(uri.getScheme())
                ? new Uri[]{uri} : null);
    }

    @Override
    public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused) enterFullscreen();
    }

    private void enterFullscreen() {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) {
                controller.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                controller.hide(WindowInsets.Type.systemBars());
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                    | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
        }
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        if (romPicker != null) { romPicker.onReceiveValue(null); romPicker = null; }
        if (web != null) web.destroy();
        super.onDestroy();
    }
}
