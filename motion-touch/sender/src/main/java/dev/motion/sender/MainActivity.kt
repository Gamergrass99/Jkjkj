package dev.motion.sender

import android.app.Activity
import android.content.Context
import android.hardware.SensorManager
import android.net.wifi.WifiManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.HandlerThread
import android.text.InputType
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.SeekBar
import android.widget.Switch
import android.widget.TextView
import java.net.InetAddress
import kotlin.math.roundToInt

class MainActivity : Activity() {
    private val thread = HandlerThread("motion-sender")
    private lateinit var worker: Handler
    private lateinit var stream: MotionStream
    private lateinit var status: TextView
    private lateinit var setup: Button
    private lateinit var connect: Button
    private lateinit var address: EditText
    private lateinit var port: EditText
    private lateinit var recenter: Button
    private lateinit var automatic: Switch
    private lateinit var hold: Button
    private lateinit var sensitivity: SeekBar
    private var active = false
    private var wifiLock: WifiManager.WifiLock? = null
    private val settings by lazy { getPreferences(Context.MODE_PRIVATE) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        thread.start()
        worker = Handler(thread.looper)
        stream = MotionStream(getSystemService(SensorManager::class.java), worker) { message ->
            runOnUiThread {
                if (active) {
                    status.text = message
                    if (!message.startsWith("Streaming")) updateConnection(false)
                }
            }
        }

        val spacing = (18 * resources.displayMetrics.density).toInt()
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(spacing, spacing, spacing, spacing)
            isFocusableInTouchMode = true
        }
        fun label(text: String) = TextView(this).apply { this.text = text; content.addView(this) }
        fun button(text: String) = Button(this).apply { this.text = text; content.addView(this) }
        fun field(hint: String, value: String, type: Int) = EditText(this).apply {
            this.hint = hint
            inputType = type
            setSingleLine(true)
            setText(value)
            content.addView(this)
        }

        label("Motion Touch").textSize = 26f
        label("Point the back of your phone toward the game screen and tap Recenter.")
        address = field("Receiver IPv4 address", settings.getString("address", "") ?: "", InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI)
        port = field("UDP port", settings.getString("port", "4210") ?: "4210", InputType.TYPE_CLASS_NUMBER)
        address.visibility = View.GONE
        port.visibility = View.GONE
        setup = button("Find receiver")
        setup.setOnClickListener {
            showWirelessSetup(address.text.toString(), port.text.toString().toIntOrNull() ?: 4210) { host, udp ->
                address.setText(host)
                port.setText(udp.toString())
                settings.edit().putString("address", host).putString("port", udp.toString()).apply()
                status.text = "Receiver ready. Tap Start."
            }
        }
        button("Gameplay connection settings").setOnClickListener {
            val visibility = if (address.visibility == View.VISIBLE) View.GONE else View.VISIBLE
            address.visibility = visibility
            port.visibility = visibility
        }
        connect = button("Start")
        status = label("Stopped")
        val sensitivityLabel = label("Sensitivity")
        sensitivity = SeekBar(this).apply {
            max = 150
            progress = settings.getInt("sensitivity", 50)
            sensitivityLabel.text = sensitivityText(progress)
            content.addView(this)
        }
        automatic = Switch(this).apply {
            text = "Automatic slicing"
            isChecked = settings.getBoolean("automatic", true)
            content.addView(this)
        }
        recenter = button("Recenter")
        hold = button("Hold to slice").apply { minHeight = spacing * 5 }
        connect.setOnClickListener { if (active) disconnect() else start() }
        recenter.setOnClickListener { worker.post { stream.recenter() } }
        automatic.setOnCheckedChangeListener { _, value ->
            settings.edit().putBoolean("automatic", value).apply()
            hold.isEnabled = active && !value
            worker.post { stream.setAutomatic(value) }
        }
        sensitivity.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(bar: SeekBar, value: Int, fromUser: Boolean) {
                sensitivityLabel.text = sensitivityText(value)
                worker.post { stream.setGain(gain(value)) }
            }

            override fun onStartTrackingTouch(bar: SeekBar) = Unit

            override fun onStopTrackingTouch(bar: SeekBar) {
                settings.edit().putInt("sensitivity", bar.progress).apply()
            }
        })
        hold.setOnTouchListener { view, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    view.parent.requestDisallowInterceptTouchEvent(true)
                    view.isPressed = true
                    worker.post { stream.setHeld(true) }
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    view.isPressed = false
                    worker.post { stream.setHeld(false) }
                    if (event.actionMasked == MotionEvent.ACTION_UP) view.performClick()
                }
            }
            true
        }
        setContentView(ScrollView(this).apply { addView(content) })
        content.requestFocus()
        updateConnection(false)
    }

    private fun gain(progress: Int) = 0.35f + progress * 0.013f

    private fun sensitivityText(progress: Int) = "Sensitivity · ${(gain(progress) * 100).roundToInt()}%"

    private fun receiverEndpoint(): Pair<InetAddress, Int>? {
        val host = address.text.toString().trim()
        val parts = host.split('.')
        val octets = parts.map { it.toIntOrNull() }
        if (octets.size != 4 || octets.any { it == null || it !in 0..255 }) {
            address.visibility = View.VISIBLE
            address.error = "Enter the receiver’s IPv4 address"
            return null
        }
        val targetPort = port.text.toString().trim().toIntOrNull()
        if (targetPort == null || targetPort !in 1..65535) {
            port.visibility = View.VISIBLE
            port.error = "Enter a port from 1 to 65535"
            return null
        }
        val target = InetAddress.getByAddress(ByteArray(4) { octets[it]!!.toByte() })
        settings.edit().putString("address", host).putString("port", targetPort.toString()).apply()
        return target to targetPort
    }

    private fun start() {
        if (address.text.isBlank()) {
            setup.performClick()
            return
        }
        val (target, targetPort) = receiverEndpoint() ?: return
        getSystemService(InputMethodManager::class.java).hideSoftInputFromWindow(address.windowToken, 0)
        val scale = gain(sensitivity.progress)
        val auto = automatic.isChecked
        updateConnection(true)
        status.text = "Starting…"
        worker.post { stream.start(target, targetPort, scale, auto) }
    }

    private fun disconnect() {
        if (!active) return
        updateConnection(false)
        status.text = "Stopped"
        worker.post { stream.stop() }
    }

    private fun updateConnection(connected: Boolean) {
        if (connected && !active && Build.VERSION.SDK_INT >= 29) {
            val wifi = applicationContext.getSystemService(WifiManager::class.java)
            wifiLock = wifi?.createWifiLock(WifiManager.WIFI_MODE_FULL_LOW_LATENCY, "MotionTouch")?.also {
                it.acquire()
            }
        } else if (!connected && active) {
            wifiLock?.release()
            wifiLock = null
        }
        active = connected
        connect.text = if (connected) "Stop" else "Start"
        address.isEnabled = !connected
        port.isEnabled = !connected
        setup.isEnabled = !connected
        recenter.isEnabled = connected
        hold.isEnabled = connected && !automatic.isChecked
    }

    override fun onPause() {
        disconnect()
        super.onPause()
    }

    override fun onDestroy() {
        thread.quitSafely()
        super.onDestroy()
    }
}
