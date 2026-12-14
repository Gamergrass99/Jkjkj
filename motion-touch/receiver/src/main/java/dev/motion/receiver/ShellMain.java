package dev.motion.receiver;

import android.os.SystemClock;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;

public final class ShellMain {
    private static final int MAGIC = 0x4d54;
    private static final int PACKET_SIZE = 16;
    private static final long TIMEOUT_MS = 180;

    public static void main(String[] args) throws Exception {
        if (android.os.Looper.myLooper() == null) android.os.Looper.prepareMainLooper();
        Touch touch = new Touch();
        if (args.length == 1 && "--probe".equals(args[0])) {
            try {
                touch.sample(32768, 32768, true, SystemClock.uptimeMillis());
                touch.sample(34568, 32768, true, SystemClock.uptimeMillis());
            } finally {
                touch.release(SystemClock.uptimeMillis());
            }
            System.out.println("Touch probe accepted");
            return;
        }
        int port = args.length == 0 ? 4210 : Integer.parseInt(args[0]);
        if (port < 1 || port > 65535) throw new IllegalArgumentException("Invalid UDP port");

        // DisplayManagerGlobal may register callbacks on the main looper. Keep it available.
        Thread listener = new Thread(() -> {
            try {
                listen(touch, port);
            } catch (Exception error) {
                error.printStackTrace(System.err);
                System.exit(1);
            }
        }, "motion-udp");
        listener.start();
        android.os.Looper.loop();
    }

    private static void listen(Touch touch, int port) throws Exception {
        ByteBuffer packet = ByteBuffer.allocateDirect(PACKET_SIZE + 1);
        SocketAddress peer = null;
        int session = 0;
        int sequence = 0;
        int stroke = 0;
        long deadline = 0;
        try (DatagramChannel udp = DatagramChannel.open(); Selector selector = Selector.open()) {
            udp.socket().setReceiveBufferSize(4096);
            udp.configureBlocking(false);
            udp.socket().bind(new InetSocketAddress(port));
            udp.register(selector, SelectionKey.OP_READ);
            System.out.println("Listening on UDP " + port);
            while (true) {
                long now = SystemClock.uptimeMillis();
                if (peer != null && now >= deadline) {
                    touch.release(now);
                    peer = null;
                }
                if (peer == null) selector.select();
                else selector.select(Math.max(1, deadline - now));
                selector.selectedKeys().clear();

                int x = 0;
                int y = 0;
                int flags = 0;
                boolean fresh = false;
                // Bound each drain so sustained traffic cannot starve touch dispatch.
                for (int i = 0; i < 32; i++) {
                    packet.clear();
                    SocketAddress source = udp.receive(packet);
                    if (source == null) break;
                    if (packet.position() != PACKET_SIZE) continue;
                    packet.flip();
                    if ((packet.getShort() & 0xffff) != MAGIC || packet.get() != 1) continue;
                    int nextFlags = packet.get() & 0xff;
                    int nextSession = packet.getInt();
                    int nextSequence = packet.getInt();
                    now = SystemClock.uptimeMillis();
                    if (peer != null && now >= deadline) {
                        touch.release(now);
                        peer = null;
                    }
                    if (peer != null && (!peer.equals(source) || session != nextSession
                            || nextSequence - sequence <= 0)) continue;
                    peer = source;
                    session = nextSession;
                    sequence = nextSequence;
                    deadline = now + TIMEOUT_MS;
                    x = packet.getShort() & 0xffff;
                    y = packet.getShort() & 0xffff;
                    flags = nextFlags;
                    fresh = true;
                }
                if (fresh) {
                    now = SystemClock.uptimeMillis();
                    int nextStroke = flags >>> 1;
                    // A new stroke needs a fresh DOWN even if coalescing dropped its preceding UP.
                    if (nextStroke != stroke) touch.release(now);
                    stroke = nextStroke;
                    touch.sample(x, y, (flags & 1) != 0, now);
                }
            }
        } finally {
            touch.release(SystemClock.uptimeMillis());
        }
    }
}
