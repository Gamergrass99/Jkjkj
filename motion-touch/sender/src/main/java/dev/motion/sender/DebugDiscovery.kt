package dev.motion.sender

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.net.wifi.WifiManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import java.net.Inet4Address

internal class DebugDiscovery(context: Context, private val changed: (List<Device>) -> Unit) :
    AutoCloseable {
    data class Device(val address: String, val pairingPort: Int?, val connectionPort: Int?)

    private val manager = context.getSystemService(NsdManager::class.java)
    private val multicast = context.getSystemService(WifiManager::class.java)
        ?.createMulticastLock("MotionTouchDiscovery")
    private val main = Handler(Looper.getMainLooper())
    private val pending = linkedMapOf<String, NsdServiceInfo>()
    private val visible = mutableSetOf<String>()
    private val resolved = mutableMapOf<String, Triple<String, Int, Boolean>>()
    private val listeners = mutableListOf<NsdManager.DiscoveryListener>()
    private var resolving = false
    private var closed = false

    fun start() {
        runCatching { multicast?.acquire() }
        browse("_adb-tls-connect._tcp.")
        browse("_adb-tls-pairing._tcp.")
    }

    private fun browse(type: String) {
        val nsd = manager ?: return
        val listener = object : NsdManager.DiscoveryListener {
            override fun onDiscoveryStarted(type: String) = Unit
            override fun onDiscoveryStopped(type: String) = Unit
            override fun onStartDiscoveryFailed(type: String, error: Int) = Unit
            override fun onStopDiscoveryFailed(type: String, error: Int) = Unit

            override fun onServiceFound(service: NsdServiceInfo) {
                main.post {
                    if (closed) return@post
                    val key = type + service.serviceName
                    if (visible.add(key)) {
                        pending[key] = service
                        resolveNext()
                    }
                }
            }

            override fun onServiceLost(service: NsdServiceInfo) {
                main.post {
                    if (closed) return@post
                    val key = type + service.serviceName
                    visible.remove(key)
                    pending.remove(key)
                    if (resolved.remove(key) != null) publish()
                }
            }
        }
        listeners += listener
        runCatching { nsd.discoverServices(type, NsdManager.PROTOCOL_DNS_SD, listener) }
    }

    @Suppress("DEPRECATION")
    private fun resolveNext() {
        val nsd = manager ?: return
        if (closed || resolving) return
        val (key, next) = pending.entries.firstOrNull() ?: return
        pending.remove(key)
        resolving = true
        fun finish(service: NsdServiceInfo?) {
            main.post {
                if (closed) return@post
                resolving = false
                val host = if (Build.VERSION.SDK_INT >= 34) {
                    service?.hostAddresses?.filterIsInstance<Inet4Address>()?.firstOrNull()
                } else {
                    service?.host as? Inet4Address
                }
                if (service != null && host != null && key in visible && service.port in 1..65535) {
                    resolved[key] = Triple(host.hostAddress!!, service.port, key.startsWith("_adb-tls-pairing"))
                    publish()
                } else if (service == null) {
                    visible.remove(key)
                }
                resolveNext()
            }
        }
        try {
            nsd.resolveService(next, object : NsdManager.ResolveListener {
                override fun onResolveFailed(service: NsdServiceInfo, error: Int) = finish(null)
                override fun onServiceResolved(service: NsdServiceInfo) = finish(service)
            })
        } catch (_: IllegalArgumentException) {
            finish(null)
        }
    }

    private fun publish() {
        changed(resolved.values.groupBy { it.first }.map { (host, entries) ->
            Device(host, entries.firstOrNull { it.third }?.second, entries.firstOrNull { !it.third }?.second)
        }.sortedBy { it.address })
    }

    override fun close() {
        closed = true
        listeners.forEach { listener -> runCatching { manager?.stopServiceDiscovery(listener) } }
        listeners.clear()
        pending.clear()
        if (multicast?.isHeld == true) multicast.release()
    }
}
