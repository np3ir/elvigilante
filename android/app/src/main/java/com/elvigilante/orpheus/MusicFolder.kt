package com.elvigilante.orpheus

import android.content.ContentValues
import android.content.Context
import android.media.MediaScannerConnection
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.MediaStore
import java.io.File

private const val VIDEOS = "Movies/OrpheusDL"
private const val ROOM = 1_000_000_000L  // stop before a card is completely full, as with the phone

/** Where songs end up: the phone's Music folder, through MediaStore, or the folder the owner chose. */
class MusicFolder(private val context: Context) {
    private val resolver = context.contentResolver

    /** '', or why nothing can be saved now: 'folder' (deleted, or its card is out) or 'space'. */
    fun trouble() = trouble(Saving.tree(context))

    private fun trouble(tree: Uri?): String {
        if (tree == null) return ""
        return when {
            !there(DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))) -> "folder"
            (Saving.free(context, tree) ?: Long.MAX_VALUE) < ROOM -> "space"
            else -> ""
        }
    }

    fun publish(path: String, folder: String, name: String) = publish(Saving.tree(context), path, folder, name)

    private fun publish(tree: Uri?, path: String, folder: String, name: String): String = tree
        ?.let { publishIn(it, File(path), folder.removePrefix(Saving.DEFAULT).trim('/'), name) } ?: publishInPhone(path, folder, name, audioType(name),
            MediaStore.Audio.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY))

    private fun audioType(name: String) = when (name.substringAfterLast('.')) {
        "mp3" -> "audio/mpeg"
        "m4a" -> "audio/mp4"
        else -> "audio/flac"
    }

    /** MP3, AAC and what came without FLAC: with the rest of the songs, unless the owner chose a folder for them. */
    private fun otherTree() = Saving.otherTree(context) ?: Saving.tree(context)
    fun publishOther(path: String, folder: String, name: String) = publish(otherTree(), path, folder, name)
    fun otherTrouble() = trouble(otherTree())
    fun otherFolder() = otherTree()?.let(Saving::name) ?: Saving.DEFAULT
    fun otherShown(folder: String) = otherFolder() + folder.removePrefix(Saving.DEFAULT)

    /** Videos go to their own place: Android does not take them in Music. */
    fun videoFolder() = Saving.videoTree(context)?.let(Saving::name)
        ?: if (Saving.tree(context) == null) VIDEOS else Saving.label(context) + "/Videos"

    /** [trouble] for the place of the videos. */
    fun videoTrouble(): String {
        val tree = Saving.videoTree(context) ?: return trouble()
        return if (there(DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree)))) "" else "folder"
    }

    fun publishVideo(path: String, folder: String, name: String): String = Saving.videoTree(context)
        ?.let { publishIn(it, File(path), folder, name) }
        ?: Saving.tree(context)?.let { publishIn(it, File(path), "Videos/$folder", name) }
        ?: publishInPhone(path, "$VIDEOS/$folder".trimEnd('/'), name, if (name.endsWith(".mp4")) "video/mp4" else "video/mp2t",
            MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY))

    /** A folder as the owner knows it: the chosen one instead of the usual one. */
    fun shown(folder: String) = Saving.label(context) + folder.removePrefix(Saving.DEFAULT)

    private fun there(document: Uri): Boolean = try {
        resolver.query(document, arrayOf(DocumentsContract.Document.COLUMN_DOCUMENT_ID), null, null, null)?.use { it.count > 0 } ?: false
    } catch (e: Exception) {
        false
    }

    /** In the phone's own storage the id of a document is its path. */
    private fun child(parent: Uri, name: String): Uri {
        val id = DocumentsContract.getDocumentId(parent)
        return DocumentsContract.buildDocumentUriUsingTree(parent, if (id.endsWith(':')) id + name else "$id/$name")
    }

    /** Copied under another name until it is complete, so no player sees half a song. */
    private fun publishIn(tree: Uri, file: File, folder: String, name: String): String {
        val refused = both("Android no dejó crear el archivo", "Android did not allow creating the file")
        var parent = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))
        for (part in folder.split('/').filter { it.isNotEmpty() }) {
            val next = child(parent, part)
            parent = if (there(next)) next
                else checkNotNull(DocumentsContract.createDocument(resolver, parent, DocumentsContract.Document.MIME_TYPE_DIR, part)) { refused }
        }
        child(parent, "$name.part").let { if (there(it)) DocumentsContract.deleteDocument(resolver, it) }  // the app died while copying
        val partial = checkNotNull(DocumentsContract.createDocument(resolver, parent, "application/octet-stream", "$name.part")) { refused }
        try {
            val copied = checkNotNull(resolver.openOutputStream(partial)) {
                both("Android no dejó escribir el archivo", "Android did not allow writing the file") }
                .use { to -> file.inputStream().use { it.copyTo(to) } }
            check(copied == file.length()) { both("La copia quedó incompleta", "The copy is incomplete") }
            val done = checkNotNull(DocumentsContract.renameDocument(resolver, partial, name)) { refused }
            tellPlayers(done)
            return done.toString()
        } catch (e: Exception) {
            try { DocumentsContract.deleteDocument(resolver, partial) } catch (gone: Exception) { }
            throw e
        }
    }

    private fun tellPlayers(document: Uri) =
        MediaScannerConnection.scanFile(context, arrayOf(Saving.file(DocumentsContract.getDocumentId(document)).path), null, null)

    /** The file stays invisible to players (IS_PENDING) until it is complete. */
    private fun publishInPhone(path: String, folder: String, name: String, mime: String, collection: Uri): String {
        val file = File(path)
        val values = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, name)
            put(MediaStore.MediaColumns.MIME_TYPE, mime)
            put(MediaStore.MediaColumns.RELATIVE_PATH, folder)
            put(MediaStore.MediaColumns.IS_PENDING, 1)
        }
        val uri = checkNotNull(resolver.insert(collection, values)) {
            both("Android no dejó crear el archivo", "Android did not allow creating the file") }
        try {
            val copied = checkNotNull(resolver.openOutputStream(uri)) {
                both("Android no dejó escribir el archivo", "Android did not allow writing the file") }
                .use { to -> file.inputStream().use { it.copyTo(to) } }
            check(copied == file.length()) { both("La copia quedó incompleta", "The copy is incomplete") }
            values.clear()
            values.put(MediaStore.MediaColumns.IS_PENDING, 0)
            check(resolver.update(uri, values, null, null) == 1) {
                both("Android no publicó el archivo", "Android did not publish the file") }
        } catch (e: Exception) {
            resolver.delete(uri, null, null)
            throw e
        }
        return uri.toString()
    }

    /** False when the owner deleted it. A query leaves out unfinished files and the bin. */
    fun exists(uri: String): Boolean = try {
        val parsed = Uri.parse(uri)
        val listed = resolver.query(parsed, arrayOf(MediaStore.MediaColumns._ID), null, null, null)
            ?.use { it.count > 0 } ?: false
        listed && resolver.openFileDescriptor(parsed, "r")?.use { it.statSize > 0 } ?: false
    } catch (e: Exception) {
        false
    }

    /** The album in the file's tag, or '' when Android does not know the file. */
    fun album(uri: String): String = try {
        resolver.query(Uri.parse(uri), arrayOf(MediaStore.Audio.AudioColumns.ALBUM), null, null, null)
            ?.use { if (it.moveToFirst()) it.getString(0) else null }.orEmpty()
    } catch (e: Exception) {
        ""
    }

    /** Android may refuse if the app was reinstalled since: the old copy just stays. */
    fun delete(uri: String) {
        try {
            val file = Uri.parse(uri)
            if (inChosenFolder(file)) {
                DocumentsContract.deleteDocument(resolver, file)
                tellPlayers(file)
            } else resolver.delete(file, null, null)
        } catch (e: Exception) {
        }
    }

    private fun inChosenFolder(file: Uri) = file.authority != MediaStore.AUTHORITY

    /** Only cosmetic: the song is already safe under its first name. The address, which may change, is returned. */
    fun rename(uri: String, name: String): String {
        try {
            val file = Uri.parse(uri)
            if (inChosenFolder(file)) {
                if (DocumentsContract.getDocumentId(file).substringAfterLast('/') == name) return uri
                val renamed = DocumentsContract.renameDocument(resolver, file, name) ?: return uri
                tellPlayers(file)
                tellPlayers(renamed)
                return renamed.toString()
            }
            val values = ContentValues().apply { put(MediaStore.MediaColumns.DISPLAY_NAME, name) }
            resolver.update(file, values, null, null)
        } catch (e: Exception) {
        }
        return uri
    }
}
