package dev.motion.sender

import android.content.Context
import android.util.AtomicFile
import io.github.muntashirakon.adb.AbsAdbConnectionManager
import org.bouncycastle.cert.jcajce.JcaX509CertificateConverter
import org.bouncycastle.cert.jcajce.JcaX509v3CertificateBuilder
import org.bouncycastle.operator.jcajce.JcaContentSignerBuilder
import java.io.DataInputStream
import java.io.DataOutputStream
import java.io.File
import java.io.FileNotFoundException
import java.io.IOException
import java.math.BigInteger
import java.security.KeyFactory
import java.security.KeyPairGenerator
import java.security.PrivateKey
import java.security.cert.CertificateFactory
import java.security.cert.X509Certificate
import java.security.spec.PKCS8EncodedKeySpec
import java.util.Date
import java.util.concurrent.TimeUnit
import javax.security.auth.x500.X500Principal

internal class ReceiverAdb(context: Context) : AbsAdbConnectionManager() {
    private val identity = loadIdentity(AtomicFile(File(context.noBackupFilesDir, "receiver-adb-key")))

    init {
        setApi(30)
        setTimeout(12, TimeUnit.SECONDS)
    }

    override fun getPrivateKey() = identity.first
    override fun getCertificate() = identity.second
    override fun getDeviceName() = "Motion Touch"

    fun setup(host: String, adbPort: Int, udpPort: Int, probe: Boolean): String {
        require(adbPort in 1..65535 && udpPort in 1..65535)
        if (!connect(host, adbPort)) throw IOException("Could not connect to Wireless debugging")
        val launch = "app_process /system/bin --nice-name=motion-touch dev.motion.receiver.ShellMain"
        val findApk = "CLASSPATH=\$(pm path dev.motion.receiver | sed -n '1s/^package://p'); " +
            "if [ -z \"\$CLASSPATH\" ]; then echo 'Install Motion Touch Receiver first.'; exit 1; fi; " +
            "export CLASSPATH; "
        val command = if (probe) {
            "$findApk$launch --probe 2>&1"
        } else {
            findApk + """
                pidfile=/data/local/tmp/motion-touch-$udpPort.pid
                oldpid=${'$'}(cat "${'$'}pidfile" 2>/dev/null)
                case "${'$'}oldpid" in
                    ''|*[!0-9]*) ;;
                    *) if [ "${'$'}(cat /proc/${'$'}oldpid/comm 2>/dev/null)" = motion-touch ]; then
                           echo 'Listening on UDP $udpPort'; exit 0
                       fi ;;
                esac
                log=${'$'}(mktemp /data/local/tmp/motion-touch.XXXXXX) || exit 1
                nohup $launch $udpPort </dev/null >"${'$'}log" 2>&1 &
                pid=${'$'}!
                for attempt in 1 2 3 4 5 6 7 8 9 10; do
                    if grep -q '^Listening on UDP $udpPort' "${'$'}log"; then
                        echo "${'$'}pid" >"${'$'}pidfile"
                        rm -f "${'$'}log"
                        echo 'Listening on UDP $udpPort'
                        exit 0
                    fi
                    kill -0 "${'$'}pid" 2>/dev/null || break
                    sleep 0.3
                done
                kill "${'$'}pid" 2>/dev/null
                cat "${'$'}log"
                rm -f "${'$'}log"
            """.trimIndent()
        }
        // Keep the authenticated ADB connection entirely outside the motion path.
        val complete = "MOTION_TOUCH_SETUP_DONE"
        val expected = if (probe) "Touch probe accepted" else "Listening on UDP $udpPort"
        val output = openStream("shell:($command); echo $complete").use { stream ->
            val bytes = ByteArray(1024)
            val reply = StringBuilder()
            while (reply.length < 4096) {
                val read = stream.read(bytes, 0, bytes.size)
                if (read < 0) break
                reply.append(String(bytes, 0, read, Charsets.UTF_8))
                if (reply.lineSequence().any { it.trim() == complete }) break
            }
            reply.toString().substringBefore(complete).trim()
        }
        if (output.lineSequence().any { it.trim() == expected }) return expected
        throw IOException(output.ifEmpty { "Receiver did not confirm startup. Check Wireless debugging and retry." })
    }

    private companion object {
        @Synchronized
        fun loadIdentity(file: AtomicFile): Pair<PrivateKey, X509Certificate> {
            try {
                DataInputStream(file.openRead()).use { input ->
                    val keyBytes = ByteArray(input.readUnsignedShort())
                    input.readFully(keyBytes)
                    val key = KeyFactory.getInstance("RSA").generatePrivate(PKCS8EncodedKeySpec(keyBytes))
                    val certificate = CertificateFactory.getInstance("X.509").generateCertificate(input)
                    return key to certificate as X509Certificate
                }
            } catch (_: FileNotFoundException) {
                // First setup on this installation.
            }
            val key = KeyPairGenerator.getInstance("RSA").apply { initialize(2048) }.generateKeyPair()
            val name = X500Principal("CN=Motion Touch")
            val now = System.currentTimeMillis()
            val builder = JcaX509v3CertificateBuilder(
                name, BigInteger.valueOf(now), Date(now - 86_400_000L),
                Date(now + 10L * 365 * 86_400_000L), name, key.public
            )
            val signer = JcaContentSignerBuilder("SHA256withRSA").build(key.private)
            val certificate = JcaX509CertificateConverter().getCertificate(builder.build(signer))
            val output = file.startWrite()
            try {
                DataOutputStream(output).apply {
                    writeShort(key.private.encoded.size)
                    write(key.private.encoded)
                    write(certificate.encoded)
                    flush()
                }
                file.finishWrite(output)
            } catch (error: Exception) {
                file.failWrite(output)
                throw error
            }
            return key.private to certificate
        }
    }
}
