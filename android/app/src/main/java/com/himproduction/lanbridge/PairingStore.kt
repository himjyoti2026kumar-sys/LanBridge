package com.himproduction.lanbridge

import android.content.Context
import org.json.JSONObject

data class PairingConfig(
    val pcName: String,
    val ip: String,
    val port: Int,
    val token: String,
    val certSha256: String
) {
    fun baseHttpsUrl(): String = "https://$ip:$port"
    fun wsUrl(deviceName: String): String {
        val encodedName = java.net.URLEncoder.encode(deviceName, "UTF-8")
        val encodedToken = java.net.URLEncoder.encode(token, "UTF-8")
        return "wss://$ip:$port/ws?token=$encodedToken&device=$encodedName"
    }
}

object PairingStore {
    private const val PREFS = "him_lanbridge_prefs"

    fun save(context: Context, cfg: PairingConfig) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
            .putString("pc_name", cfg.pcName)
            .putString("ip", cfg.ip)
            .putInt("port", cfg.port)
            .putString("token", cfg.token)
            .putString("sha256", cfg.certSha256.lowercase())
            .apply()
    }

    fun load(context: Context): PairingConfig? {
        val sp = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val ip = sp.getString("ip", null) ?: return null
        val token = sp.getString("token", null) ?: return null
        val sha = sp.getString("sha256", null) ?: return null
        return PairingConfig(
            pcName = sp.getString("pc_name", "Windows PC") ?: "Windows PC",
            ip = ip,
            port = sp.getInt("port", 53318),
            token = token,
            certSha256 = sha
        )
    }

    fun clearPairing(context: Context) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
            .remove("pc_name")
            .remove("ip")
            .remove("port")
            .remove("token")
            .remove("sha256")
            .apply()
    }

    fun isTextOnlyMode(context: Context): Boolean {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getBoolean("text_only_mode", false)
    }

    fun setTextOnlyMode(context: Context, enabled: Boolean) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
            .putBoolean("text_only_mode", enabled)
            .apply()
    }

    fun isIntroEnabled(context: Context): Boolean {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getBoolean("intro_enabled", true)
    }

    fun setIntroEnabled(context: Context, enabled: Boolean) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
            .putBoolean("intro_enabled", enabled)
            .apply()
    }

    fun parseQrJson(raw: String): PairingConfig? {
        return try {
            val obj = JSONObject(raw)
            if (obj.optString("app") != "HIM-LanBridge") return null
            val ip = obj.getString("ip")
            val port = obj.optInt("port", 53318)
            val token = obj.getString("token")
            val sha = obj.getString("sha256")
            val name = obj.optString("name", "Windows PC")
            PairingConfig(name, ip, port, token, sha.lowercase())
        } catch (_: Exception) {
            null
        }
    }
}
