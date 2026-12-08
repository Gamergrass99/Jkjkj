package dev.motion.receiver;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.LinkAddress;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.Bundle;
import android.provider.Settings;
import android.view.Gravity;
import android.view.MotionEvent;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.net.Inet4Address;

public final class ReceiverActivity extends Activity {
    private TextView address;
    private TextView touchTest;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        int padding = (int) (20 * getResources().getDisplayMetrics().density);
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(padding, padding, padding, padding);
        TextView title = new TextView(this);
        title.setText("Motion Touch Receiver");
        title.setTextSize(24);
        content.addView(title);

        address = new TextView(this);
        address.setTextIsSelectable(true);
        address.setVisibility(android.view.View.GONE);
        content.addView(address);
        TextView steps = new TextView(this);
        steps.setText(android.os.Build.VERSION.SDK_INT >= 30
                ? "Turn on Wireless debugging. On your controller phone, tap Find receiver. For first-time pairing, open Pair device with pairing code here in Settings."
                : "Enable ADB debugging. On the controller, open Find receiver and use Manual setup.");
        content.addView(steps);
        Button settings = new Button(this);
        settings.setText("Open Developer options");
        settings.setOnClickListener(view -> {
            try {
                startActivity(new Intent(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS));
            } catch (ActivityNotFoundException unavailable) {
                startActivity(new Intent(Settings.ACTION_SETTINGS));
            }
        });
        content.addView(settings);
        Button manual = new Button(this);
        manual.setText("Show manual connection details");
        manual.setOnClickListener(view -> {
            boolean show = address.getVisibility() != android.view.View.VISIBLE;
            address.setVisibility(show ? android.view.View.VISIBLE : android.view.View.GONE);
            manual.setText(show ? "Hide manual connection details" : "Show manual connection details");
        });
        content.addView(manual);

        touchTest = new TextView(this);
        touchTest.setGravity(Gravity.CENTER);
        touchTest.setText("Touch test area");
        touchTest.setOnTouchListener((view, event) -> {
            if (event.getActionMasked() == MotionEvent.ACTION_UP) {
                touchTest.setText("Touch received");
                view.performClick();
            }
            return true;
        });
        content.addView(touchTest, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(content);
    }

    @Override protected void onResume() {
        super.onResume();
        String ip = localAddress();
        address.setText(ip == null ? "Use the IP shown in Wireless debugging. Default gameplay port 4210."
                : "Wi-Fi or Ethernet address " + ip + "\nDefault gameplay port 4210");
    }

    private String localAddress() {
        ConnectivityManager connectivity = getSystemService(ConnectivityManager.class);
        if (connectivity == null) return null;
        for (Network network : connectivity.getAllNetworks()) {
            NetworkCapabilities capabilities = connectivity.getNetworkCapabilities(network);
            if (capabilities == null || (!capabilities.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
                    && !capabilities.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET))) continue;
            LinkProperties link = connectivity.getLinkProperties(network);
            if (link == null) continue;
            for (LinkAddress address : link.getLinkAddresses()) {
                if (address.getAddress() instanceof Inet4Address) {
                    return address.getAddress().getHostAddress();
                }
            }
        }
        return null;
    }
}
