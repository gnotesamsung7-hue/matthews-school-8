package com.markdave.matthewsschool8;

import android.app.Activity;
import android.content.Context;
import android.net.wifi.WifiManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.Closeable;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;

/**
 * Co-op for 2 to 4 phones over local Wi-Fi or a hotspot.
 * The host phone opens a small game server (TCP port 47331) and announces itself
 * with a UDP broadcast every second (port 47332). Joining phones listen for
 * those announcements, then connect. Messages are one JSON line each.
 * JavaScript sees this object as window.MS8Native; replies arrive on window.MS8Lan.
 */
public class LanBridge {
    static final int PORT = 47331;
    static final int BEACON_PORT = 47332;

    private final Activity act;
    private final WebView web;

    private volatile boolean hosting = false;
    private volatile boolean scanning = false;
    private volatile int gen = 0;
    private volatile ServerSocket server;
    /** Connected phones. The host numbers its guests 1 to 3; a guest has one entry, 0, which is the host. */
    private final Map<Integer, Peer> peers = new ConcurrentHashMap<>();
    private volatile DatagramSocket beaconSock;
    private volatile DatagramSocket listenSock;
    private WifiManager.MulticastLock lock;

    private static final class Peer {
        final Socket sock;
        final BufferedWriter out;
        final ExecutorService writer = Executors.newSingleThreadExecutor();   // one each, so a slow phone never holds up the others

        Peer(Socket s) throws IOException {
            sock = s;
            out = new BufferedWriter(new OutputStreamWriter(s.getOutputStream(), StandardCharsets.UTF_8));
        }

        void send(String m) {
            try {
                writer.execute(() -> {
                    try { out.write(m); out.write('\n'); out.flush(); } catch (Exception ignored) { }
                });
            } catch (RejectedExecutionException ignored) { }
        }

        void close() { writer.shutdownNow(); closeQuiet(sock); }
    }

    LanBridge(Activity act, WebView web) {
        this.act = act;
        this.web = web;
    }

    @JavascriptInterface
    public boolean isApp() { return true; }

    @JavascriptInterface
    public void exit() { act.runOnUiThread(act::finish); }

    /** Start hosting. Returns this phone's Wi-Fi addresses as a JSON array. */
    @JavascriptInterface
    public synchronized String host(final String label) {
        stop();
        final int my = ++gen;
        hosting = true;

        new Thread(() -> {
            try {
                ServerSocket ss = new ServerSocket();
                ss.setReuseAddress(true);
                ss.bind(new InetSocketAddress(PORT));
                server = ss;
                while (hosting && my == gen) {
                    Socket s = ss.accept();
                    int id = freeSlot();
                    if (id == 0) { closeQuiet(s); continue; }   // four phones at most
                    try { attach(id, s, my); } catch (IOException e) { closeQuiet(s); }
                }
            } catch (Exception e) {
                if (hosting && my == gen) call("onError", JSONObject.quote("Couldn’t open the game on this phone: " + e.getMessage()));
            }
        }, "ms8-accept").start();

        new Thread(() -> {
            try {
                DatagramSocket ds = new DatagramSocket();
                ds.setBroadcast(true);
                beaconSock = ds;
                byte[] msg = ("MS81\t" + label.replace('\t', ' ') + "\t" + PORT).getBytes(StandardCharsets.UTF_8);
                while (hosting && my == gen) {
                    if (freeSlot() != 0) {
                        for (InetAddress b : broadcasts()) {
                            try { ds.send(new DatagramPacket(msg, msg.length, b, BEACON_PORT)); } catch (Exception ignored) { }
                        }
                    }
                    Thread.sleep(1000);
                }
            } catch (Exception ignored) { }
        }, "ms8-beacon").start();

        return ips().toString();
    }

    /** Listen for hosts on the same Wi-Fi; each one found is sent to MS8Lan.onFound. */
    @JavascriptInterface
    public synchronized void scan() {
        stopScan();
        scanning = true;
        try {
            WifiManager wm = (WifiManager) act.getApplicationContext().getSystemService(Context.WIFI_SERVICE);
            if (wm != null) {
                lock = wm.createMulticastLock("matthews-school-8");
                lock.setReferenceCounted(false);
                lock.acquire();
            }
        } catch (Exception ignored) { }

        new Thread(() -> {
            DatagramSocket ds = null;
            try {
                ds = new DatagramSocket(null);
                ds.setReuseAddress(true);
                ds.setBroadcast(true);
                ds.bind(new InetSocketAddress(BEACON_PORT));
                ds.setSoTimeout(1000);
                listenSock = ds;
                byte[] buf = new byte[512];
                while (scanning) {
                    try {
                        DatagramPacket p = new DatagramPacket(buf, buf.length);
                        ds.receive(p);
                        String[] f = new String(p.getData(), 0, p.getLength(), StandardCharsets.UTF_8).split("\t");
                        if (f.length >= 3 && "MS81".equals(f[0])) {
                            JSONObject o = new JSONObject();
                            o.put("name", f[1]);
                            o.put("ip", p.getAddress().getHostAddress());
                            call("onFound", JSONObject.quote(o.toString()));
                        }
                    } catch (SocketTimeoutException ignored) { }
                }
            } catch (Exception e) {
                if (scanning) call("onError", JSONObject.quote("Couldn’t look for games. You can still scan the code or type the number."));
            } finally {
                if (ds != null) ds.close();
            }
        }, "ms8-scan").start();
    }

    /** Connect to a host. Takes one address, or several separated by commas (tried in order). */
    @JavascriptInterface
    public synchronized void join(final String ips) {
        stop();
        final int my = ++gen;
        final String all = ips == null ? "" : ips.trim();
        new Thread(() -> {
            for (String ip : all.split(",")) {
                Socket s = new Socket();
                try {
                    s.connect(new InetSocketAddress(ip.trim(), PORT), 4000);
                    if (my != gen) { closeQuiet(s); return; }
                    attach(0, s, my);
                    return;
                } catch (Exception e) {
                    closeQuiet(s);
                }
            }
            if (my == gen) call("onError", JSONObject.quote("Couldn’t reach Player 1. Check that both phones are on the same Wi-Fi or hotspot."));
        }, "ms8-join").start();
    }

    /** Send one message. On the host, id 1 to 3 is one guest and 0 is everyone. A guest always uses 0. Never blocks the game. */
    @JavascriptInterface
    public void send(final int id, final String m) {
        if (m == null) return;
        if (id != 0) { Peer p = peers.get(id); if (p != null) p.send(m); }
        else for (Peer p : peers.values()) p.send(m);
    }

    /** Close everything (called when leaving co-op). */
    @JavascriptInterface
    public synchronized void stop() {
        gen++;
        hosting = false;
        stopScan();
        ServerSocket ss = server; server = null; closeQuiet(ss);
        DatagramSocket b = beaconSock; beaconSock = null; if (b != null) b.close();
        for (Peer p : peers.values()) p.close();
        peers.clear();
    }

    private int freeSlot() {
        for (int i = 1; i <= 3; i++) if (!peers.containsKey(i)) return i;
        return 0;
    }

    private synchronized void attach(final int id, final Socket s, final int my) throws IOException {
        if (my != gen) { closeQuiet(s); return; }
        s.setTcpNoDelay(true);
        s.setKeepAlive(true);
        final Peer p = new Peer(s);
        peers.put(id, p);
        call("onOpen", "" + id);
        new Thread(() -> {
            try {
                BufferedReader in = new BufferedReader(new InputStreamReader(s.getInputStream(), StandardCharsets.UTF_8), 65536);
                String line;
                while ((line = in.readLine()) != null && my == gen) call("onMsg", id + "," + JSONObject.quote(line));
            } catch (Exception ignored) {
            } finally {
                p.close();
                if (peers.remove(id, p) && my == gen) call("onClose", "" + id);
            }
        }, "ms8-read").start();
    }

    private synchronized void stopScan() {
        scanning = false;
        DatagramSocket l = listenSock; listenSock = null; if (l != null) l.close();
        if (lock != null) {
            try { lock.release(); } catch (Exception ignored) { }
            lock = null;
        }
    }

    /** args is ready-made JavaScript: numbers, or text already quoted with JSONObject.quote. */
    private void call(String fn, String args) {
        final String js = "window.MS8Lan&&MS8Lan." + fn + "(" + args + ")";
        web.post(() -> web.evaluateJavascript(js, null));
    }

    private static boolean skipInterface(String name) {
        if (name == null) return false;
        return name.startsWith("rmnet") || name.startsWith("ccmni") || name.startsWith("tun")
                || name.startsWith("dummy") || name.startsWith("ip6") || name.startsWith("v4-");
    }

    private static JSONArray ips() {
        JSONArray a = new JSONArray();
        try {
            for (NetworkInterface ni : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!ni.isUp() || ni.isLoopback() || skipInterface(ni.getName())) continue;
                for (InetAddress ad : Collections.list(ni.getInetAddresses())) {
                    if (ad instanceof Inet4Address && !ad.isLoopbackAddress() && ad.isSiteLocalAddress()) a.put(ad.getHostAddress());
                }
            }
        } catch (Exception ignored) { }
        if (a.length() == 0) {
            // No private address found: list any IPv4 address so the host can still share one.
            try {
                for (NetworkInterface ni : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                    if (!ni.isUp() || ni.isLoopback()) continue;
                    for (InetAddress ad : Collections.list(ni.getInetAddresses())) {
                        if (ad instanceof Inet4Address && !ad.isLoopbackAddress()) a.put(ad.getHostAddress());
                    }
                }
            } catch (Exception ignored) { }
        }
        return a;
    }

    private static List<InetAddress> broadcasts() {
        List<InetAddress> list = new ArrayList<>();
        try {
            for (NetworkInterface ni : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!ni.isUp() || ni.isLoopback() || skipInterface(ni.getName())) continue;
                for (InterfaceAddress ia : ni.getInterfaceAddresses()) {
                    InetAddress b = ia.getBroadcast();
                    if (b != null) list.add(b);
                }
            }
        } catch (Exception ignored) { }
        try { list.add(InetAddress.getByName("255.255.255.255")); } catch (Exception ignored) { }
        return list;
    }

    private static void closeQuiet(Closeable c) {
        if (c == null) return;
        try { c.close(); } catch (Exception ignored) { }
    }
}
