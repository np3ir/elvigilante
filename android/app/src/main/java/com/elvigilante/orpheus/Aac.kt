package com.elvigilante.orpheus

import android.media.MediaCodec
import android.media.MediaCodecInfo
import android.media.MediaCodecList
import android.media.MediaFormat
import android.media.MediaMuxer
import android.util.Log
import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder

private const val AAC = MediaFormat.MIMETYPE_AUDIO_AAC
private const val BITRATE = 256_000
private const val WAIT = 10_000L  // microseconds
private const val TAIL = 4096       // samples of silence after the song: the encoder keeps its last frames otherwise

/** A 16-bit WAV of native/lossy into an .m4a at 256 kbps, with the AAC encoder Android brings (Fraunhofer's, the same
 *  library as the computer's). "" when it is complete, or what went wrong. */
fun toAac(wav: String, m4a: String): String {
    var codec: MediaCodec? = null
    var muxer: MediaMuxer? = null
    return try {
        RandomAccessFile(wav, "r").use { file ->
            val head = ByteArray(44).also(file::readFully)
            val numbers = ByteBuffer.wrap(head).order(ByteOrder.LITTLE_ENDIAN)
            val (channels, rate) = numbers.getShort(22).toInt() to numbers.getInt(24)
            val format = MediaFormat.createAudioFormat(AAC, rate, channels).apply {
                setInteger(MediaFormat.KEY_AAC_PROFILE, MediaCodecInfo.CodecProfileLevel.AACObjectLC)
                setInteger(MediaFormat.KEY_BIT_RATE, BITRATE)
            }
            val encoder = MediaCodec.createByCodecName(encoder(format)).also { codec = it }
            encoder.configure(format, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE)
            encoder.start()
            val out = MediaMuxer(m4a, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4).also { muxer = it }
            val info = MediaCodec.BufferInfo()
            val frame = channels * 2
            var (track, sent, given) = Triple(-1, 0L, false)
            var tail = TAIL * frame
            while (true) {
                if (!given) {
                    val slot = encoder.dequeueInputBuffer(WAIT)
                    if (slot >= 0) {
                        val buffer = checkNotNull(encoder.getInputBuffer(slot))
                        buffer.limit(buffer.capacity() / frame * frame)
                        var size = readFully(file, buffer)
                        if (size == 0 && tail > 0) {
                            size = minOf(tail, buffer.remaining())
                            buffer.put(ByteArray(size))
                            tail -= size
                        }
                        given = size == 0
                        encoder.queueInputBuffer(slot, 0, size, sent / frame * 1_000_000 / rate,
                            if (given) MediaCodec.BUFFER_FLAG_END_OF_STREAM else 0)
                        sent += size
                    }
                }
                val slot = encoder.dequeueOutputBuffer(info, if (given) WAIT else 0)
                if (slot == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    track = out.addTrack(encoder.outputFormat)
                    out.start()
                }
                if (slot < 0) continue
                if (info.flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG == 0 && info.size > 0)
                    out.writeSampleData(track, checkNotNull(encoder.getOutputBuffer(slot)), info)
                encoder.releaseOutputBuffer(slot, false)
                if (info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) break
            }
            out.stop()
        }
        ""
    } catch (e: Exception) {
        Log.e("Orpheus", "aac: " + e.javaClass.name)
        File(m4a).delete()
        e.javaClass.simpleName
    } finally {
        try { codec?.release() } catch (e: Exception) { }
        try { muxer?.release() } catch (e: Exception) { }
    }
}

/** Android's own, by name: a maker may put another one first. */
private fun encoder(format: MediaFormat): String {
    val list = MediaCodecList(MediaCodecList.REGULAR_CODECS)
    return list.codecInfos.firstOrNull { it.isEncoder && it.name == "c2.android.aac.encoder" }?.name
        ?: checkNotNull(list.findEncoderForFormat(format)) { "no AAC encoder" }
}

private fun readFully(file: RandomAccessFile, buffer: ByteBuffer): Int {
    var total = 0
    while (buffer.hasRemaining()) {
        val size = file.channel.read(buffer)
        if (size < 0) break
        total += size
    }
    return total
}
