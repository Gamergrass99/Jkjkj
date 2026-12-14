package dev.motion.sender

import android.app.Activity
import android.app.AlertDialog
import android.text.InputType
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import kotlin.concurrent.thread

internal fun Activity.showWirelessSetup(host: String, udpPort: Int) {
    val content = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        val inset = (20 * resources.displayMetrics.density).toInt()
        setPadding(inset, 0, inset, inset)
    }
    fun label(value: String) = TextView(this).apply { text = value; content.addView(this) }
    fun field(label: String) = EditText(this).apply {
        hint = label
        inputType = InputType.TYPE_CLASS_NUMBER
        setSingleLine()
        content.addView(this)
    }
    fun button(label: String) = Button(this).apply { text = label; content.addView(this) }

    label("Receiver $host · UDP $udpPort")
    label("On the receiver, enable Wireless debugging and open Pair device with pairing code.")
    val pairingPort = field("Pairing port")
    val code = field("Six-digit pairing code")
    val pair = button("Pair")
    label("Use the port on the main Wireless debugging screen. For Fire TV ADB debugging, use 5555.")
    val adbPort = field("ADB connection port")
    val test = button("Test touch")
    val launch = button("Launch receiver")
    val status = label("")
    val dialog = AlertDialog.Builder(this)
        .setTitle("Receiver setup")
        .setView(ScrollView(this).apply { addView(content) })
        .setNegativeButton("Close", null)
        .show()

    fun port(input: EditText): Int? {
        val value = input.text.toString().toIntOrNull()
        if (value == null || value !in 1..65535) {
            input.error = "Enter a port from 1 to 65535"
            return null
        }
        return value
    }

    fun run(progress: String, action: (ReceiverAdb) -> String) {
        pair.isEnabled = false
        test.isEnabled = false
        launch.isEnabled = false
        status.text = progress
        val context = applicationContext
        thread(name = "motion-adb-setup") {
            val result = try {
                val adb = ReceiverAdb(context)
                try {
                    action(adb)
                } finally {
                    adb.disconnect()
                }
            } catch (error: Exception) {
                error.message?.take(350) ?: "ADB setup failed. Check the receiver address and port."
            } catch (_: LinkageError) {
                "Wireless pairing is unavailable on this Android build."
            }
            runOnUiThread {
                if (dialog.isShowing && !isDestroyed) {
                    status.text = result
                    pair.isEnabled = true
                    test.isEnabled = true
                    launch.isEnabled = true
                }
            }
        }
    }
    pair.setOnClickListener {
        val selectedPort = port(pairingPort) ?: return@setOnClickListener
        val pin = code.text.toString()
        if (pin.length != 6 || pin.any { it !in '0'..'9' }) {
            code.error = "Enter the six-digit pairing code"
            return@setOnClickListener
        }
        code.text.clear()
        run("Pairing…") { adb ->
            if (!adb.pair(host, selectedPort, pin)) error("Pairing failed")
            "Paired. Enter the connection port below."
        }
    }
    test.setOnClickListener {
        val selectedPort = port(adbPort) ?: return@setOnClickListener
        run("Testing a short center swipe…") { adb -> adb.setup(host, selectedPort, udpPort, true) }
    }
    launch.setOnClickListener {
        val selectedPort = port(adbPort) ?: return@setOnClickListener
        run("Launching receiver…") { adb -> adb.setup(host, selectedPort, udpPort, false) }
    }
}
