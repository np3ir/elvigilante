package com.elvigilante.orpheus

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.DocumentsContract
import java.io.File

/** Where and how songs are saved, as the owner chose. The names of the choices are those of naming.py. */
object Saving {
    const val DEFAULT = "Music/OrpheusDL"
    private const val PHONE_FILES = "com.android.externalstorage.documents"  // the phone's own memory and its cards

    private fun memory(context: Context) = context.getSharedPreferences("screen", Context.MODE_PRIVATE)

    fun folders(context: Context) = memory(context).getString("folders", null).orEmpty()
    fun names(context: Context) = memory(context).getString("names", null).orEmpty()
    fun setNaming(context: Context, folders: String, names: String) =
        memory(context).edit().putString("folders", folders).putString("names", names).apply()

    fun videoFolders(context: Context) = memory(context).getString("video_folders", null).orEmpty()
    fun videoNames(context: Context) = memory(context).getString("video_names", null).orEmpty()
    fun setVideoNaming(context: Context, folders: String, names: String) =
        memory(context).edit().putString("video_folders", folders).putString("video_names", names).apply()

    /** An artist link also brings the artist's videos. */
    fun videosWithArtist(context: Context) = memory(context).getBoolean("artist_videos", false)
    fun setVideosWithArtist(context: Context, on: Boolean) = memory(context).edit().putBoolean("artist_videos", on).apply()

    /** A song no service has in FLAC comes in the best there is. */
    fun anyQuality(context: Context) = memory(context).getBoolean("any_quality", false)
    fun setAnyQuality(context: Context, on: Boolean) = memory(context).edit().putBoolean("any_quality", on).apply()

    /** The folder chosen for videos alone, or null: then they go with the songs. */
    fun videoTree(context: Context): Uri? = memory(context).getString("video_tree", null)?.let(Uri::parse)

    /** The folder chosen for MP3, AAC and what came without FLAC, or null: then they go with the rest of the songs. */
    fun otherTree(context: Context): Uri? = memory(context).getString("other_tree", null)?.let(Uri::parse)

    /** The chosen folder, or null for the usual one. */
    fun tree(context: Context): Uri? = memory(context).getString("save_tree", null)?.let(Uri::parse)

    /** False when it is not a folder of the phone (a cloud, for instance). The permission of the earlier
     *  folders is kept: that is how their songs are still recognised. */
    fun setTree(context: Context, tree: Uri?, key: String = "save_tree"): Boolean {
        if (tree != null) {
            if (tree.authority != PHONE_FILES) return false
            context.contentResolver.takePersistableUriPermission(tree,
                Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
        }
        memory(context).edit().putString(key, tree?.toString()).apply()
        return true
    }

    fun label(context: Context): String = tree(context)?.let(::name) ?: DEFAULT

    fun name(tree: Uri): String {
        val (volume, path) = split(DocumentsContract.getTreeDocumentId(tree))
        return if (volume == "primary") path else (t("Tarjeta SD", "SD card") + "/$path").trimEnd('/')
    }

    /** 'primary:Music/Mine' or '12AB-34CD:Mine' */
    private fun split(id: String): Pair<String, String> {
        val path = id.substringAfter(':', "")
        return if (id.startsWith("home:")) "primary" to "Documents/$path".trimEnd('/') else id.substringBefore(':') to path
    }

    /** The real path of a document, only to ask about it. */
    fun file(id: String): File {
        val (volume, path) = split(id)
        return File(if (volume == "primary") "/storage/emulated/0" else "/storage/$volume", path)
    }

    /** Free bytes where songs are saved, or null when Android does not say. */
    fun free(context: Context, tree: Uri? = tree(context)): Long? =
        tree?.let { file(DocumentsContract.getTreeDocumentId(it).substringBefore(':') + ":").usableSpace }?.takeIf { it > 0 }
}
