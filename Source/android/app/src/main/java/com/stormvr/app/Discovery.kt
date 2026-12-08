package com.stormvr.app

import org.json.JSONObject
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.NetworkInterface
import java.net.SocketTimeoutException

/** Um PC com o StormVR rodando na mesma rede. */
data class FoundPc(val name: String, val ip: String, val pose: Int, val web: Int)

/**
 * Acha os PCs com o StormVR na rede local, sem digitar IP: manda um broadcast UDP "STORMVR?" e junta as respostas
 * (quem responde é a bandeja do StormVR no PC). Chamar FORA da thread principal; dura no máximo [timeoutMs].
 */
object Discovery {
    const val PORT = 5559
    private val QUERY = "STORMVR?".toByteArray(Charsets.US_ASCII)

    fun find(timeoutMs: Int = 1500): List<FoundPc> {
        val found = LinkedHashMap<String, FoundPc>()
        var sock: DatagramSocket? = null
        try {
            sock = DatagramSocket().apply { broadcast = true; soTimeout = 250 }
            val targets = LinkedHashSet<InetAddress>()
            targets.add(InetAddress.getByName("255.255.255.255"))
            try {                                            // broadcast de cada rede (ex.: 192.168.0.255): alguns aparelhos não enviam o geral pelo Wi-Fi
                NetworkInterface.getNetworkInterfaces()?.let { en ->
                    for (ni in en) {
                        if (!ni.isUp || ni.isLoopback) continue
                        for (ia in ni.interfaceAddresses) ia.broadcast?.let { targets.add(it) }
                    }
                }
            } catch (e: Exception) { }
            val end = System.currentTimeMillis() + timeoutMs
            var lastSend = 0L
            val buf = ByteArray(512)
            while (System.currentTimeMillis() < end) {
                val now = System.currentTimeMillis()
                if (now - lastSend >= 500) {                 // repete a pergunta: UDP pode perder pacote
                    for (t in targets) try { sock.send(DatagramPacket(QUERY, QUERY.size, t, PORT)) } catch (e: Exception) { }
                    lastSend = now
                }
                try {
                    val p = DatagramPacket(buf, buf.size)
                    sock.receive(p)
                    val text = String(p.data, 0, p.length, Charsets.US_ASCII)
                    if (!text.startsWith("STORMVR!")) continue
                    val j = JSONObject(text.substring(8))
                    val ip = p.address.hostAddress ?: continue
                    found[ip] = FoundPc(j.optString("name", ip), ip, j.optInt("pose", 5556), j.optInt("web", 8787))
                } catch (e: SocketTimeoutException) {
                } catch (e: Exception) {
                }
            }
        } catch (e: Exception) {
        } finally {
            try { sock?.close() } catch (e: Exception) { }
        }
        return found.values.toList()
    }
}
