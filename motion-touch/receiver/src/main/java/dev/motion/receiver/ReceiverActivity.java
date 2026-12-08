package dev.motion.receiver;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.os.Bundle;
import android.provider.Settings;
import android.view.Gravity;
import android.view.MotionEvent;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.SocketException;
import java.util.ArrayList;
import java.util.Collections;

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
        content.addView(address);
        TextView steps = new TextView(this);
        steps.setText("Enable Wireless debugging in Developer options. Then open Receiver setup on the controller phone to pair and launch. Fire TV uses ADB debugging.");
        content.addView(steps);
        Button settings = new Button(this);
        settings.setText("Developer options");
        settings.setOnClickListener(view -> {
            try {
                startActivity(new Intent(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS));
            } catch (ActivityNotFoundException unavailable) {
                startActivity(new Intent(Settings.ACTION_SETTINGS));
            }
        });
        content.addView(settings);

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
        ArrayList<String> addresses = new ArrayList<>();
        try {
            for (NetworkInterface network : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                for (InetAddress ip : Collections.list(network.getInetAddresses())) {
                    if (ip instanceof Inet4Address && !ip.isLoopbackAddress() && ip.isSiteLocalAddress()) {
                        addresses.add(ip.getHostAddress());
                    }
                }
            }
        } catch (SocketException unavailable) {
            addresses.clear();
        }
        address.setText(addresses.isEmpty() ? "Use the IP shown in Wireless debugging."
                : "Receiver address\n" + android.text.TextUtils.join("\n", addresses));
    }
}
