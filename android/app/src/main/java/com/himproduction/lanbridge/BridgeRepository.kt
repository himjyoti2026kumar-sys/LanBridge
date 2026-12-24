package com.himproduction.lanbridge

import android.content.ClipData
import android.content.ClipboardManager
import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import android.provider.OpenableColumns
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.BufferedSink
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.security.MessageDigest
import java.util.concurrent.CopyOnWriteArrayList

data class FeedItem(
    val id: String,
    val title: String,
    val subtitle: String,
    val textPayload: String? = null,
    val fileId: String? = null,
    val filename: String? = null,
    val isOutgoing: Boolean = false
)

object BridgeRepository {
    private val repoScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val mainHandler = Handler(Looper.getMainLooper())
    private var reconnectJob: Job? = null

    private val _connected = MutableStateFlow(false)
    val connected: StateFlow<Boolean> = _connected

    private val _statusText = MutableStateFlow("Not paired")
    val statusText: StateFlow<String> = _statusText

    private val _feed = MutableStateFlow<List<FeedItem>>(emptyList())
    val feed: StateFlow<List<FeedItem>> = _feed

    private val items = CopyOnWriteArrayList<FeedItem>()
    private var client: OkHttpClient? = null
    private var webSocket: WebSocket? = null
    private var activeConfig: PairingConfig? = null
    private var appContext: Context? = null

    @Volatile
    private var keepAlive = false

    @Volatile
    private var lastReceivedTextHash: String = ""

    @Volatile
    private var lastReceivedAtMs: Long = 0L

    var onIncomingFileOffer: ((fileId: String, filename: String, size: Long) -> Unit)? = null
    var onIncomingPcText: ((text: String, fromPc: String) -> Unit)? = null

    fun clearFeed() {
        items.clear()
        _feed.value = emptyList()
    }

    private fun pushFeed(item: FeedItem) {
        items.add(0, item)
        while (items.size > 50) items.removeAt(items.lastIndex)
        _feed.value = items.toList()
    }

    private fun sha256(text: String): String {
        val bytes = MessageDigest.getInstance("SHA-256").digest(text.toByteArray(Charsets.UTF_8))
        return bytes.joinToString("") { "%02x".format(it) }
    }

    fun deviceDisplayName(): String {
        val m = Build.MODEL?.trim().orEmpty()
        return if (m.isNotEmpty()) m else "Android Phone"
    }

    /** Safely write PC text onto Android clipboard on the Main Looper (prevents OEM/Looper crashes). */
    fun writeClipboardSafely(appCtx: Context, text: String) {
        lastReceivedTextHash = sha256(text)
        lastReceivedAtMs = System.currentTimeMillis()
        mainHandler.post {
            try {
                val cm = appCtx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                cm.setPrimaryClip(ClipData.newPlainText("LanBridge PC", text))
            } catch (_: Throwable) {
                // Notification Copy button acts as guaranteed fallback if OEM restricts background writes
            }
        }
    }

    fun connect(context: Context, cfg: PairingConfig) {
        appContext = context.applicationContext
        keepAlive = true
        reconnectJob?.cancel()
        openSocket(context.applicationContext, cfg)
    }

    private fun openSocket(ctx: Context, cfg: PairingConfig) {
        try { webSocket?.close(1000, "reconnect") } catch (_: Exception) {}
        webSocket = null
        activeConfig = cfg
        _statusText.value = "Connecting to ${cfg.pcName} (${cfg.ip})…"
        val okClient = PinnedTlsClient.create(cfg.certSha256, cfg.ip)
        client = okClient

        val req = Request.Builder()
            .url(cfg.wsUrl(deviceDisplayName()))
            .build()

        webSocket = okClient.newWebSocket(req, object : WebSocketListener() {
            override fun onOpen(ws: WebSocket, response: Response) {
                _connected.value = true
                _statusText.value = "Connected · ${cfg.ip}"
            }

            override fun onMessage(ws: WebSocket, text: String) {
                handleServerMessage(ctx, text)
            }

            override fun onClosed(ws: WebSocket, code: Int, reason: String) {
                _connected.value = false
                if (code == 4401) {
                    keepAlive = false
                    _statusText.value = "Token expired — re-scan PC QR"
                } else {
                    _statusText.value = "Disconnected — retrying…"
                    scheduleReconnect()
                }
            }

            override fun onFailure(ws: WebSocket, t: Throwable, response: Response?) {
                _connected.value = false
                _statusText.value = "Offline — retrying on Wi-Fi…"
                scheduleReconnect()
            }
        })
    }

    private fun scheduleReconnect() {
        if (!keepAlive) return
        val ctx = appContext ?: return
        val cfg = activeConfig ?: return
        reconnectJob?.cancel()
        reconnectJob = repoScope.launch {
            delay(4000L)
            if (keepAlive && !_connected.value) {
                openSocket(ctx, cfg)
            }
        }
    }

    fun disconnect() {
        keepAlive = false
        reconnectJob?.cancel()
        try { webSocket?.close(1000, "bye") } catch (_: Exception) {}
        webSocket = null
        _connected.value = false
    }

    private fun handleServerMessage(appCtx: Context, raw: String) {
        try {
            val obj = JSONObject(raw)
            when (obj.optString("type")) {
                "welcome" -> {
                    val ip = activeConfig?.ip ?: "LAN"
                    _statusText.value = "Connected · $ip"
                }
                "clip_text" -> {
                    val clip = obj.optString("text", "")
                    val from = obj.optString("from", activeConfig?.pcName ?: "Windows PC")
                    if (clip.isNotEmpty()) {
                        writeClipboardSafely(appCtx, clip)
                        pushFeed(
                            FeedItem(
                                id = System.nanoTime().toString(),
                                title = "PC → Phone",
                                subtitle = clip.take(240),
                                textPayload = clip,
                                isOutgoing = false
                            )
                        )
                        onIncomingPcText?.invoke(clip, from)
                    }
                }
                "file_offer" -> {
                    if (PairingStore.isTextOnlyMode(appCtx)) return
                    val fid = obj.optString("file_id", "")
                    val fname = obj.optString("filename", "file.bin")
                    val size = obj.optLong("size", 0L)
                    if (fid.isNotEmpty()) {
                        pushFeed(
                            FeedItem(
                                id = fid,
                                title = "PC Sent File",
                                subtitle = "$fname (${formatBytes(size)})",
                                fileId = fid,
                                filename = fname,
                                isOutgoing = false
                            )
                        )
                        onIncomingFileOffer?.invoke(fid, fname, size)
                    }
                }
            }
        } catch (_: Exception) {}
    }

    /** Pull the latest text directly from the Windows PC clipboard over HTTPS GET /api/clipboard. */
    suspend fun pullPcClipboard(context: Context): Result<String> = withContext(Dispatchers.IO) {
        val cfg = activeConfig ?: PairingStore.load(context)
            ?: return@withContext Result.failure(IllegalStateException("Pair with Windows PC first"))
        val okClient = client ?: PinnedTlsClient.create(cfg.certSha256, cfg.ip).also { client = it }
        try {
            val req = Request.Builder()
                .url("${cfg.baseHttpsUrl()}/api/clipboard")
                .header("X-Auth-Token", cfg.token)
                .get()
                .build()
            okClient.newCall(req).execute().use { resp ->
                if (!resp.isSuccessful) {
                    return@withContext Result.failure(IllegalStateException("HTTP ${resp.code}"))
                }
                val json = JSONObject(resp.body?.string() ?: "{}")
                val text = json.optString("text", "")
                if (text.isBlank()) {
                    return@withContext Result.failure(IllegalStateException("PC clipboard has no text"))
                }
                writeClipboardSafely(context.applicationContext, text)
                pushFeed(
                    FeedItem(
                        id = System.nanoTime().toString(),
                        title = "Pulled from PC",
                        subtitle = text.take(240),
                        textPayload = text,
                        isOutgoing = false
                    )
                )
                Result.success(text)
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    fun sendClipboardText(text: String): Boolean {
        val clean = text.trim()
        if (clean.isEmpty()) return false
        val now = System.currentTimeMillis()
        if (sha256(clean) == lastReceivedTextHash && (now - lastReceivedAtMs) < 1800L) {
            return false
        }
        val ws = webSocket ?: return false
        val payload = JSONObject()
            .put("type", "clip_text")
            .put("text", clean)
            .toString()
        val sent = ws.send(payload)
        if (sent) {
            pushFeed(
                FeedItem(
                    id = System.nanoTime().toString(),
                    title = "You → PC",
                    subtitle = clean.take(240),
                    textPayload = clean,
                    isOutgoing = true
                )
            )
        }
        return sent
    }

    /** Sends clipboard over active WebSocket, or falls back to direct HTTPS POST /api/clipboard. */
    suspend fun sendClipboardReliable(context: Context, text: String): Boolean = withContext(Dispatchers.IO) {
        val clean = text.trim()
        if (clean.isEmpty()) return@withContext false
        if (_connected.value && sendClipboardText(clean)) {
            return@withContext true
        }
        val cfg = activeConfig ?: PairingStore.load(context) ?: return@withContext false
        val okClient = client ?: PinnedTlsClient.create(cfg.certSha256, cfg.ip).also { client = it }
        try {
            val jsonBody = JSONObject().put("text", clean).toString()
                .toRequestBody("application/json; charset=utf-8".toMediaType())
            val req = Request.Builder()
                .url("${cfg.baseHttpsUrl()}/api/clipboard")
                .header("X-Auth-Token", cfg.token)
                .header("X-Device-Name", deviceDisplayName())
                .post(jsonBody)
                .build()
            okClient.newCall(req).execute().use { resp ->
                if (resp.isSuccessful) {
                    pushFeed(
                        FeedItem(
                            id = System.nanoTime().toString(),
                            title = "You → PC",
                            subtitle = clean.take(240),
                            textPayload = clean,
                            isOutgoing = true
                        )
                    )
                    true
                } else false
            }
        } catch (_: Exception) {
            false
        }
    }

    suspend fun uploadUri(
        context: Context,
        uri: Uri,
        pasteToClipboard: Boolean,
        overrideName: String? = null
    ): Result<String> = withContext(Dispatchers.IO) {
        val cfg = activeConfig ?: PairingStore.load(context)
            ?: return@withContext Result.failure(IllegalStateException("Pair with Windows PC first"))
        val okClient = client ?: PinnedTlsClient.create(cfg.certSha256, cfg.ip).also { client = it }

        try {
            val resolver = context.contentResolver
            val fileName = overrideName ?: queryFilename(context, uri)
            val mime = resolver.getType(uri) ?: "application/octet-stream"

            val digest = MessageDigest.getInstance("SHA-256")
            resolver.openInputStream(uri)?.use { input ->
                val buf = ByteArray(64 * 1024)
                while (true) {
                    val read = input.read(buf)
                    if (read <= 0) break
                    digest.update(buf, 0, read)
                }
            } ?: return@withContext Result.failure(IllegalStateException("Unable to open file"))
            val expectedSha = digest.digest().joinToString("") { "%02x".format(it) }

            val streamBody = object : RequestBody() {
                override fun contentType() = mime.toMediaTypeOrNull()
                override fun writeTo(sink: BufferedSink) {
                    resolver.openInputStream(uri)?.use { input ->
                        val buf = ByteArray(64 * 1024)
                        while (true) {
                            val read = input.read(buf)
                            if (read <= 0) break
                            sink.write(buf, 0, read)
                        }
                    }
                }
            }

            val multipart = MultipartBody.Builder()
                .setType(MultipartBody.FORM)
                .addFormDataPart("file", fileName, streamBody)
                .build()

            val request = Request.Builder()
                .url("${cfg.baseHttpsUrl()}/api/upload")
                .header("X-Auth-Token", cfg.token)
                .header("X-Device-Name", deviceDisplayName())
                .header("X-Paste-Clipboard", if (pasteToClipboard) "1" else "0")
                .header("X-Expected-Sha256", expectedSha)
                .post(multipart)
                .build()

            okClient.newCall(request).execute().use { resp ->
                if (!resp.isSuccessful) {
                    return@withContext Result.failure(IllegalStateException("HTTP ${resp.code}"))
                }
                val json = JSONObject(resp.body?.string() ?: "{}")
                val savedName = json.optString("filename", fileName)
                val pasted = json.optBoolean("pasted_to_clipboard", false)
                val label = if (pasteToClipboard && pasted) {
                    "Snap → PC Ctrl+V"
                } else {
                    "File → PC"
                }
                pushFeed(
                    FeedItem(
                        id = System.nanoTime().toString(),
                        title = label,
                        subtitle = savedName,
                        isOutgoing = true
                    )
                )
                Result.success(if (pasted) "Ready to Ctrl+V on PC!" else "Saved $savedName on PC")
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun downloadOffer(context: Context, fileId: String, filename: String): Result<String> =
        withContext(Dispatchers.IO) {
            val cfg = activeConfig ?: PairingStore.load(context)
                ?: return@withContext Result.failure(IllegalStateException("Not paired"))
            val okClient = client ?: PinnedTlsClient.create(cfg.certSha256, cfg.ip)
            try {
                val url = "${cfg.baseHttpsUrl()}/api/files/$fileId?token=${java.net.URLEncoder.encode(cfg.token, "UTF-8")}"
                val req = Request.Builder().url(url).get().build()
                okClient.newCall(req).execute().use { resp ->
                    if (!resp.isSuccessful) {
                        return@withContext Result.failure(IllegalStateException("HTTP ${resp.code}"))
                    }
                    val bodyStream = resp.body?.byteStream()
                        ?: return@withContext Result.failure(IllegalStateException("Empty body"))

                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                        val values = ContentValues().apply {
                            put(MediaStore.Downloads.DISPLAY_NAME, filename)
                            put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/LanBridge")
                        }
                        val outUri = context.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
                            ?: return@withContext Result.failure(IllegalStateException("MediaStore insert failed"))
                        context.contentResolver.openOutputStream(outUri)?.use { out ->
                            bodyStream.copyTo(out)
                        }
                    } else {
                        @Suppress("DEPRECATION")
                        val dir = File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "LanBridge")
                        dir.mkdirs()
                        FileOutputStream(File(dir, filename)).use { out ->
                            bodyStream.copyTo(out)
                        }
                    }
                    Result.success("Saved to Downloads/LanBridge/$filename")
                }
            } catch (e: Exception) {
                Result.failure(e)
            }
        }

    private fun queryFilename(context: Context, uri: Uri): String {
        context.contentResolver.query(uri, null, null, null, null)?.use { c ->
            val idx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            if (idx >= 0 && c.moveToFirst()) {
                val n = c.getString(idx)
                if (!n.isNullOrBlank()) return n
            }
        }
        return "drop_${System.currentTimeMillis()}.bin"
    }

    private fun formatBytes(bytes: Long): String {
        if (bytes < 1024) return "$bytes B"
        val kb = bytes / 1024.0
        if (kb < 1024) return "%.1f KB".format(kb)
        val mb = kb / 1024.0
        return "%.1f MB".format(mb)
    }
}
