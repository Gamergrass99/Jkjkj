package dev.motion.sender

import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Handler
import java.io.IOException
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.nio.ByteBuffer
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.random.Random

internal class MotionStream(
    private val sensors: SensorManager,
    private val worker: Handler,
    private val status: (String) -> Unit
) : SensorEventListener {
    private val bytes = ByteArray(16)
    private val buffer = ByteBuffer.wrap(bytes)
    private val packet = DatagramPacket(bytes, bytes.size)
    private val matrix = FloatArray(9)
    private val center = FloatArray(9)
    private val quaternion = floatArrayOf(0f, 0f, 0f, 1f)
    private var socket: DatagramSocket? = null
    private var session = 0
    private var sequence = 0
    private var stroke = 0
    private var wasPressed = false
    private var lastGyro = 0L
    private var lastSent = 0L
    private var centered = false
    private var automatic = true
    private var held = false
    private var gain = 1f
    private var x = 32768
    private var y = 32768

    fun start(address: InetAddress, port: Int, gain: Float, automatic: Boolean) {
        stop()
        this.gain = gain
        this.automatic = automatic
        try {
            packet.address = address
            packet.port = port
            socket = DatagramSocket()
        } catch (error: IOException) {
            status(error.message ?: "Unable to open UDP socket")
            return
        }
        session = Random.nextInt()
        sequence = 0
        stroke = 0
        wasPressed = false
        lastGyro = 0
        lastSent = 0
        quaternion.fill(0f)
        quaternion[3] = 1f
        recenter()
        val sensor = listOf(Sensor.TYPE_GAME_ROTATION_VECTOR, Sensor.TYPE_GYROSCOPE)
            .firstNotNullOfOrNull { type ->
                sensors.getDefaultSensor(type)?.takeIf {
                    sensors.registerListener(this, it, 5_000, 0, worker)
                }
            }
        if (sensor == null) {
            stop()
            status("No usable rotation sensor")
        } else {
            status(if (sensor.type == Sensor.TYPE_GYROSCOPE) "Streaming · gyroscope" else "Streaming · game rotation vector")
        }
    }

    fun stop() {
        sensors.unregisterListener(this)
        send(false, reportError = false)
        socket?.close()
        socket = null
        centered = false
        held = false
    }

    fun recenter() {
        centered = false
        send(false)
    }

    fun setGain(value: Float) {
        gain = value
    }

    fun setAutomatic(value: Boolean) {
        automatic = value
        held = false
        send(centered && automatic)
    }

    fun setHeld(value: Boolean) {
        held = value
        send(centered && (automatic || held))
    }

    override fun onSensorChanged(event: SensorEvent) {
        if (socket == null) return
        if (event.sensor.type == Sensor.TYPE_GYROSCOPE) {
            integrateGyroscope(event)
            SensorManager.getRotationMatrixFromVector(matrix, quaternion)
        } else {
            SensorManager.getRotationMatrixFromVector(matrix, event.values)
        }
        if (event.timestamp - lastSent < 4_500_000L) return
        lastSent = event.timestamp
        if (!centered) {
            matrix.copyInto(center)
            centered = true
        }

        // Project the rear-facing axis onto the axes of the centered phone.
        val right = center[0] * matrix[2] + center[3] * matrix[5] + center[6] * matrix[8]
        val up = center[1] * matrix[2] + center[4] * matrix[5] + center[7] * matrix[8]
        val forward = center[2] * matrix[2] + center[5] * matrix[5] + center[8] * matrix[8]
        x = coordinate(-atan2(right, forward))
        y = coordinate(atan2(up, sqrt(right * right + forward * forward)))
        send(automatic || held)
    }

    private fun coordinate(angle: Float): Int =
        ((0.5f + angle * gain).coerceIn(0f, 1f) * 65535f).roundToInt()

    private fun integrateGyroscope(event: SensorEvent) {
        val elapsed = event.timestamp - lastGyro
        lastGyro = event.timestamp
        if (elapsed <= 0 || elapsed > 100_000_000L) return
        val wx = event.values[0]
        val wy = event.values[1]
        val wz = event.values[2]
        val speed = sqrt(wx * wx + wy * wy + wz * wz)
        if (speed < 0.00001f) return
        val halfAngle = speed * elapsed * 0.5e-9f
        val scale = sin(halfAngle) / speed
        val dx = wx * scale
        val dy = wy * scale
        val dz = wz * scale
        val dw = cos(halfAngle)
        val (qx, qy, qz, qw) = quaternion
        val nx = qw * dx + qx * dw + qy * dz - qz * dy
        val ny = qw * dy - qx * dz + qy * dw + qz * dx
        val nz = qw * dz + qx * dy - qy * dx + qz * dw
        val nw = qw * dw - qx * dx - qy * dy - qz * dz
        val norm = sqrt(nx * nx + ny * ny + nz * nz + nw * nw)
        quaternion[0] = nx / norm
        quaternion[1] = ny / norm
        quaternion[2] = nz / norm
        quaternion[3] = nw / norm
    }

    private fun send(pressed: Boolean, reportError: Boolean = true) {
        val udp = socket ?: return
        if (pressed && !wasPressed) stroke = (stroke + 1) and 0x7f
        wasPressed = pressed
        val flags = (stroke shl 1) or if (pressed) 1 else 0
        buffer.clear()
        buffer.putShort(0x4d54).put(1).put(flags.toByte())
        buffer.putInt(session).putInt(sequence++).putShort(x.toShort()).putShort(y.toShort())
        try {
            udp.send(packet)
        } catch (error: IOException) {
            if (reportError) {
                stop()
                status(error.message ?: "UDP send failed")
            }
        }
    }

    override fun onAccuracyChanged(sensor: Sensor, accuracy: Int) = Unit
}
