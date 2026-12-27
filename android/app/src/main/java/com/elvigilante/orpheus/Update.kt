package com.elvigilante.orpheus

import android.content.Context
import android.util.Log
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/** A newer version of the app, and where its APK is. */
data class Update(val version: String, val url: String)

/** Is there a newer release? As aio/update.py: asked to GitHub at most every few hours; nothing about the owner is sent. */
object Updates {
    private const val LATEST = "https://api.github.com/repos/np3ir/elvigilante/releases/latest"
    private const val FILES = "https://github.com/np3ir/elvigilante/releases/download/"
    private const val EVERY = 6 * 3_600_000L
    private const val RETRY = 600_000L  // after a failed check

    /** Null when there is none, or it can't be known. Not for the main thread. */
    @Synchronized
    fun newer(context: Context): Update? {
        val memory = context.getSharedPreferences("update", Context.MODE_PRIVATE)
        val now = System.currentTimeMillis()
        if (now !in memory.getLong("asked", 0) until memory.getLong("next", 0)) {
            val next = try {
                val found = latest()
                memory.edit().putString("version", found?.version).putString("url", found?.url).apply()
                EVERY
            } catch (e: Exception) {  // offline, rate limit: try again sooner
                Log.w("Orpheus", "update: " + e.javaClass.name)
                RETRY
            }
            memory.edit().putLong("asked", now).putLong("next", now + next).apply()
        }
        val found = Update(memory.getString("version", null) ?: return null, memory.getString("url", null) ?: return null)
        val mine = number(context.packageManager.getPackageInfo(context.packageName, 0).versionName.orEmpty()) ?: return null
        return found.takeIf { (number(it.version) ?: return null) > mine }
    }

    /** The last release, or null when it brings no APK. */
    private fun latest(): Update? {
        val ask = URL(LATEST).openConnection() as HttpURLConnection
        try {
            ask.connectTimeout = 8000
            ask.readTimeout = 8000
            ask.setRequestProperty("User-Agent", "elvigilante")
            ask.setRequestProperty("Accept", "application/vnd.github+json")
            val release = JSONObject(ask.inputStream.bufferedReader().use { it.readText() })
            val files = release.getJSONArray("assets")
            val apk = (0 until files.length()).map { files.getJSONObject(it).getString("browser_download_url") }
                .firstOrNull { it.startsWith(FILES) && it.endsWith(".apk") } ?: return null
            return Update(release.getString("tag_name").removePrefix("v"), apk)
        } finally { ask.disconnect() }
    }

    /** 2.10.0 is above 2.9.9. */
    private fun number(version: String): Long? = Regex("(\\d{1,4})\\.(\\d{1,4})\\.(\\d{1,4})").matchEntire(version)
        ?.destructured?.let { (a, b, c) -> (a.toLong() * 10_000 + b.toLong()) * 10_000 + c.toLong() }
}
