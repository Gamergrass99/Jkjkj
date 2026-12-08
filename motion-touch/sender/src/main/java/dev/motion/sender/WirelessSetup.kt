package dev.motion.sender

import android.app.Activity
import android.app.AlertDialog
import android.text.InputType
import android.view.View
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Spinner
import kotlin.concurrent.thread

internal fun Activity.showWirelessSetup(
    savedHost: String,
    savedUdpPort: Int,
    onReady: (String, Int) -> Unit
) {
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

    label("On the game device, turn on Wireless debugging. To pair for the first time, open Pair device with pairing code.")
    val devices = Spinner(this)
    content.addView(devices)
    val discoveryStatus = label("Looking for receivers on Wi-Fi…")
    val code = field("Six-digit pairing code")
    val pair = button("Pair receiver")
    val launch = button("Launch receiver")
    val test = button("Test touch")
    val status = label("")
    val manualToggle = button("Manual setup")
    val manualHost = EditText(this).apply {
        hint = "Receiver IPv4 address"
        inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
        setSingleLine()
        setText(savedHost)
        content.addView(this)
    }
    val pairingPort = field("Port from pairing popup")
    val adbPort = field("Port from Wireless debugging (5555 on TV)")
    val udpPort = field("Gameplay port")
    udpPort.setText(savedUdpPort.toString())
    val manualFields = listOf(manualHost, pairingPort, adbPort, udpPort)
    var manual = false
    manualFields.forEach { it.visibility = View.GONE }
    manualToggle.setOnClickListener {
        manual = !manual
        manualToggle.text = if (manual) "Use automatic discovery" else "Manual setup"
        manualFields.forEach { it.visibility = if (manual) View.VISIBLE else View.GONE }
        devices.visibility = if (manual) View.GONE else View.VISIBLE
        discoveryStatus.visibility = if (manual) View.GONE else View.VISIBLE
    }
    val dialog = AlertDialog.Builder(this)
        .setTitle("Receiver setup")
        .setView(ScrollView(this).apply { addView(content) })
        .setNegativeButton("Close", null)
        .show()
    var found = emptyList<DebugDiscovery.Device>()
    var selectedHost = savedHost
    devices.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
        override fun onNothingSelected(parent: AdapterView<*>?) = Unit
        override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
            found.getOrNull(position)?.let { selectedHost = it.address }
        }
    }
    val discovery = DebugDiscovery(applicationContext) { list ->
        found = list
        val rows = if (list.isEmpty()) listOf("No receiver found") else list.map { "Receiver · ${it.address}" }
        devices.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item, rows)
        val selection = list.indexOfFirst { it.address == selectedHost }
        if (selection >= 0) devices.setSelection(selection)
        discoveryStatus.text = if (list.isEmpty()) {
            "Waiting for Wireless debugging on the same Wi-Fi. Manual setup is available below."
        } else {
            "Select your receiver. Open its pairing popup only if it hasn’t been paired yet."
        }
    }
    dialog.setOnDismissListener { discovery.close() }
    discovery.start()

    fun port(input: EditText): Int? {
        val value = input.text.toString().toIntOrNull()
        if (value == null || value !in 1..65535) {
            input.error = "Enter a port from 1 to 65535"
            return null
        }
        return value
    }

    fun endpoint(pairing: Boolean): Pair<String, Int>? {
        if (manual) {
            val host = manualHost.text.toString().trim()
            val octets = host.split('.')
            if (octets.size != 4 || octets.any { it.toIntOrNull() !in 0..255 }) {
                manualHost.error = "Enter the receiver’s IPv4 address"
                return null
            }
            return host to (port(if (pairing) pairingPort else adbPort) ?: return null)
        }
        val chosen = found.getOrNull(devices.selectedItemPosition)
        val resolvedPort = if (pairing) chosen?.pairingPort else chosen?.connectionPort
        if (chosen == null || resolvedPort == null) {
            status.text = if (pairing) "Open the pairing-code popup on the receiver, then try again."
                else "Turn on Wireless debugging on the receiver and wait for it to appear."
            return null
        }
        return chosen.address to resolvedPort
    }

    fun run(progress: String, ready: Pair<String, Int>? = null, action: (ReceiverAdb) -> String) {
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
                    runCatching { adb.disconnect() }
                }
            } catch (error: Exception) {
                error.message?.take(350) ?: "ADB setup failed. Check the receiver address and port."
            } catch (_: LinkageError) {
                "Wireless pairing is unavailable on this Android build."
            }
            runOnUiThread {
                if (dialog.isShowing && !isDestroyed) {
                    status.text = result
                    if (ready != null && result == "Listening on UDP ${ready.second}") {
                        onReady(ready.first, ready.second)
                        dialog.dismiss()
                    }
                    pair.isEnabled = true
                    test.isEnabled = true
                    launch.isEnabled = true
                }
            }
        }
    }
    pair.setOnClickListener {
        val (host, selectedPort) = endpoint(true) ?: return@setOnClickListener
        val pin = code.text.toString()
        if (pin.length != 6 || pin.any { it !in '0'..'9' }) {
            code.error = "Enter the six-digit pairing code"
            return@setOnClickListener
        }
        code.text.clear()
        run("Pairing…") { adb ->
            if (!adb.pair(host, selectedPort, pin)) error("Pairing failed")
            "Paired. Tap Launch receiver."
        }
    }
    test.setOnClickListener {
        val (host, selectedPort) = endpoint(false) ?: return@setOnClickListener
        val gameplayPort = if (manual) port(udpPort) ?: return@setOnClickListener else 4210
        run("Testing a short center swipe…") { adb -> adb.setup(host, selectedPort, gameplayPort, true) }
    }
    launch.setOnClickListener {
        val (host, selectedPort) = endpoint(false) ?: return@setOnClickListener
        val gameplayPort = if (manual) port(udpPort) ?: return@setOnClickListener else 4210
        run("Launching receiver…", host to gameplayPort) { adb -> adb.setup(host, selectedPort, gameplayPort, false) }
    }
}
