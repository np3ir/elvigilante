package com.elvigilante.orpheus

import android.app.Activity
import android.app.Instrumentation
import android.os.Bundle
import com.chaquo.python.Python
import java.io.File

/** The real queue, converters and Music folder of a phone or emulator, without an account: only the download of a song is
 *  replaced, by downloads_check.py. `am instrument -w com.elvigilante.orpheus.test/com.elvigilante.orpheus.DownloadsCheck` */
class DownloadsCheck : Instrumentation() {
    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        start()
    }

    override fun onStart() {
        val said = Bundle()
        try {
            val app = targetContext.applicationContext
            val work = File(app.cacheDir, "check").apply { deleteRecursively(); mkdirs() }
            for (name in context.assets.list("").orEmpty().filter { it.endsWith(".flac") || it.endsWith(".m4a") || it.endsWith(".py") })
                context.assets.open(name).use { from -> File(work, name).outputStream().use { from.copyTo(it) } }
            Engine.init(app)
            while (!Engine.state.value.loaded) Thread.sleep(200)
            val code = File(work, "downloads_check.py").readText()
            val names = Python.getInstance().builtins.callAttr("dict")
            Python.getInstance().builtins.callAttr("exec", code, names)
            said.putString("result", names.callAttr("get", "check")!!.call(Phone(MusicFolder(app)) { false }, work.path).toString())
            finish(Activity.RESULT_OK, said)
        } catch (e: Throwable) {
            said.putString("result", "FAILED " + e.stackTraceToString())
            finish(Activity.RESULT_CANCELED, said)
        }
    }
}
