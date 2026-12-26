package com.elvigilante.orpheus

import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMuxer
import android.util.Log
import java.io.File
import java.nio.ByteBuffer

/** MPEG-TS into MP4 with what Android brings: the same picture and sound, another wrapper. */
fun remux(from: String, to: String): Boolean {
    val source = MediaExtractor()
    var muxer: MediaMuxer? = null
    return try {
        source.setDataSource(from)
        val out = MediaMuxer(to, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4).also { muxer = it }
        val tracks = mutableMapOf<Int, Int>()
        var largest = 4 shl 20
        for (i in 0 until source.trackCount) {
            val format = source.getTrackFormat(i)
            val mime = format.getString(MediaFormat.KEY_MIME).orEmpty()
            if (!mime.startsWith("video/") && !mime.startsWith("audio/")) continue
            if (format.containsKey(MediaFormat.KEY_MAX_INPUT_SIZE))
                largest = maxOf(largest, format.getInteger(MediaFormat.KEY_MAX_INPUT_SIZE))
            source.selectTrack(i)
            tracks[i] = out.addTrack(format)
        }
        check(tracks.size >= 2) { "picture or sound missing" }
        out.start()
        val buffer = ByteBuffer.allocate(largest)
        val info = MediaCodec.BufferInfo()
        while (true) {
            val size = source.readSampleData(buffer, 0)
            if (size < 0) break
            val key = source.sampleFlags and MediaExtractor.SAMPLE_FLAG_SYNC != 0
            info.set(0, size, source.sampleTime, if (key) MediaCodec.BUFFER_FLAG_KEY_FRAME else 0)
            out.writeSampleData(tracks.getValue(source.sampleTrackIndex), buffer, info)
            source.advance()
        }
        out.stop()
        true
    } catch (e: Exception) {
        Log.e("Orpheus", "remux: " + e.javaClass.name)
        File(to).delete()
        false
    } finally {
        try { muxer?.release() } catch (e: Exception) { }
        source.release()
    }
}
