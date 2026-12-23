package com.himproduction.lanbridge

import android.Manifest
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import com.google.mlkit.vision.documentscanner.GmsDocumentScannerOptions
import com.google.mlkit.vision.documentscanner.GmsDocumentScanning
import com.google.mlkit.vision.documentscanner.GmsDocumentScanningResult
import kotlinx.coroutines.launch

class MainActivity : AppCompatActivity() {

    private lateinit var tvStatus: TextView
    private lateinit var tvPeerInfo: TextView
    private lateinit var etQuickNote: EditText
    private lateinit var feedContainer: LinearLayout
    private lateinit var mediaActionsBox: LinearLayout
    private lateinit var cbTextOnly: CheckBox

    private val notifPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) {}

    private val filePickerLauncher = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) {
            Toast.makeText(this, "Uploading losslessly over Wi-Fi…", Toast.LENGTH_SHORT).show()
            lifecycleScope.launch {
                val res = BridgeRepository.uploadUri(this@MainActivity, uri, pasteToClipboard = false)
                Toast.makeText(
                    this@MainActivity,
                    res.getOrElse { "Upload failed: ${it.message}" },
                    Toast.LENGTH_SHORT
                ).show()
            }
        }
    }

    private val docScanLauncher = registerForActivityResult(
        ActivityResultContracts.StartIntentSenderForResult()
    ) { result ->
        if (result.resultCode == RESULT_OK) {
            val scanResult = GmsDocumentScanningResult.fromActivityResultIntent(result.data)
            val firstPage = scanResult?.pages?.firstOrNull()?.imageUri
            if (firstPage != null) {
                Toast.makeText(this, "Beaming straightened snap to PC Ctrl+V…", Toast.LENGTH_SHORT).show()
                lifecycleScope.launch {
                    val res = BridgeRepository.uploadUri(
                        context = this@MainActivity,
                        uri = firstPage,
                        pasteToClipboard = true,
                        overrideName = "snap_${System.currentTimeMillis()}.jpg"
                    )
                    Toast.makeText(
                        this@MainActivity,
                        res.getOrElse { "Snap upload failed: ${it.message}" },
                        Toast.LENGTH_LONG
                    ).show()
                }
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        tvStatus = findViewById(R.id.tvStatus)
        tvPeerInfo = findViewById(R.id.tvPeerInfo)
        etQuickNote = findViewById(R.id.etQuickNote)
        feedContainer = findViewById(R.id.feedContainer)
        mediaActionsBox = findViewById(R.id.mediaActionsBox)
        cbTextOnly = findViewById(R.id.cbTextOnly)

        val textOnly = PairingStore.isTextOnlyMode(this)
        cbTextOnly.isChecked = textOnly
        mediaActionsBox.visibility = if (textOnly) View.GONE else View.VISIBLE
        cbTextOnly.setOnCheckedChangeListener { _, checked ->
            PairingStore.setTextOnlyMode(this, checked)
            mediaActionsBox.visibility = if (checked) View.GONE else View.VISIBLE
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED
            ) {
                notifPermLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
        }

        findViewById<Button>(R.id.btnScanQr).setOnClickListener { startQrPairing() }
        findViewById<Button>(R.id.btnReconnect).setOnClickListener {
            val cfg = PairingStore.load(this)
            if (cfg != null) {
                LanBridgeService.start(this)
            } else {
                Toast.makeText(this, "Scan the Windows QR code first", Toast.LENGTH_SHORT).show()
            }
        }
        findViewById<Button>(R.id.btnPullPcClip).setOnClickListener { pullFromPcClipboard() }
        findViewById<Button>(R.id.btnSnapToPc).setOnClickListener { startDocumentSnap() }
        findViewById<Button>(R.id.btnSendClip).setOnClickListener { sendCurrentClipboard() }
        findViewById<Button>(R.id.btnSendFile).setOnClickListener { filePickerLauncher.launch(arrayOf("*/*")) }
        findViewById<Button>(R.id.btnPushNote).setOnClickListener {
            val txt = etQuickNote.text.toString().trim()
            if (txt.isNotEmpty()) {
                lifecycleScope.launch {
                    val ok = BridgeRepository.sendClipboardReliable(applicationContext, txt)
                    if (ok) {
                        etQuickNote.setText("")
                        Toast.makeText(this@MainActivity, "Pushed to PC clipboard!", Toast.LENGTH_SHORT).show()
                    } else {
                        Toast.makeText(this@MainActivity, "Could not reach PC on Wi-Fi", Toast.LENGTH_SHORT).show()
                    }
                }
            }
        }

        val saved = PairingStore.load(this)
        if (saved != null) {
            tvPeerInfo.text = "Paired PC: ${saved.pcName} · ${saved.ip}:${saved.port}"
            LanBridgeService.start(this)
        }

        lifecycleScope.launch {
            BridgeRepository.statusText.collect { status ->
                tvStatus.text = status
            }
        }

        lifecycleScope.launch {
            BridgeRepository.feed.collect { items ->
                renderFeed(items)
            }
        }
    }

    private fun pullFromPcClipboard() {
        lifecycleScope.launch {
            val res = BridgeRepository.pullPcClipboard(this@MainActivity)
            res.onSuccess { text ->
                Toast.makeText(
                    this@MainActivity,
                    "Copied from PC: ${text.take(40)}",
                    Toast.LENGTH_SHORT
                ).show()
            }.onFailure { err ->
                Toast.makeText(
                    this@MainActivity,
                    err.message ?: "Could not pull PC clipboard",
                    Toast.LENGTH_SHORT
                ).show()
            }
        }
    }

    private fun startQrPairing() {
        val scanner = GmsBarcodeScanning.getClient(this)
        scanner.startScan()
            .addOnSuccessListener { barcode ->
                val raw = barcode.rawValue.orEmpty()
                val parsed = PairingStore.parseQrJson(raw)
                if (parsed != null) {
                    PairingStore.save(this, parsed)
                    tvPeerInfo.text = "Paired PC: ${parsed.pcName} · ${parsed.ip}:${parsed.port}"
                    LanBridgeService.start(this)
                    Toast.makeText(this, "Paired with ${parsed.pcName}!", Toast.LENGTH_SHORT).show()
                } else {
                    Toast.makeText(this, "Not a LanBridge QR code", Toast.LENGTH_SHORT).show()
                }
            }
            .addOnFailureListener { e ->
                Toast.makeText(this, "QR scan error: ${e.message}", Toast.LENGTH_SHORT).show()
            }
    }

    private fun startDocumentSnap() {
        if (PairingStore.load(this) == null) {
            Toast.makeText(this, "Scan the Windows QR code first", Toast.LENGTH_SHORT).show()
            return
        }
        val options = GmsDocumentScannerOptions.Builder()
            .setGalleryImportAllowed(true)
            .setPageLimit(1)
            .setResultFormats(GmsDocumentScannerOptions.RESULT_FORMAT_JPEG)
            .setScannerMode(GmsDocumentScannerOptions.SCANNER_MODE_FULL)
            .build()

        GmsDocumentScanning.getClient(options)
            .getStartScanIntent(this)
            .addOnSuccessListener { intentSender ->
                docScanLauncher.launch(IntentSenderRequest.Builder(intentSender).build())
            }
            .addOnFailureListener { e ->
                Toast.makeText(this, "Scanner unavailable: ${e.message}", Toast.LENGTH_LONG).show()
            }
    }

    private fun sendCurrentClipboard() {
        val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        val clip = cm.primaryClip
        val text = if (clip != null && clip.itemCount > 0) {
            clip.getItemAt(0).coerceToText(this)?.toString().orEmpty()
        } else ""

        if (text.isBlank()) {
            Toast.makeText(this, "Android clipboard is empty", Toast.LENGTH_SHORT).show()
            return
        }
        lifecycleScope.launch {
            val ok = BridgeRepository.sendClipboardReliable(applicationContext, text)
            Toast.makeText(
                this@MainActivity,
                if (ok) "Sent clipboard to PC!" else "Could not reach PC on Wi-Fi",
                Toast.LENGTH_SHORT
            ).show()
        }
    }

    private fun renderFeed(items: List<FeedItem>) {
        feedContainer.removeAllViews()
        if (items.isEmpty()) {
            val empty = TextView(this).apply {
                text = "No transfers yet. Press Ctrl+C on Windows or tap Pull PC Text above."
                setTextColor(ContextCompat.getColor(this@MainActivity, R.color.him_muted))
                textSize = 13f
                setPadding(4, 12, 4, 12)
            }
            feedContainer.addView(empty)
            return
        }

        val pad = (10 * resources.displayMetrics.density).toInt()
        val marginBottom = (8 * resources.displayMetrics.density).toInt()
        for (item in items) {
            val card = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setBackgroundResource(R.drawable.bg_input)
                setPadding(pad, pad, pad, pad)
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                ).apply { bottomMargin = marginBottom }
            }
            val title = TextView(this).apply {
                text = item.title
                setTextColor(ContextCompat.getColor(this@MainActivity, R.color.him_green))
                textSize = 12f
            }
            val body = TextView(this).apply {
                text = item.subtitle
                setTextColor(ContextCompat.getColor(this@MainActivity, R.color.him_text))
                textSize = 14f
                setPadding(0, 4, 0, 0)
            }
            card.addView(title)
            card.addView(body)

            card.setOnClickListener {
                if (item.textPayload != null) {
                    val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    cm.setPrimaryClip(ClipData.newPlainText("LanBridge", item.textPayload))
                    Toast.makeText(this, "Copied to Android clipboard", Toast.LENGTH_SHORT).show()
                } else if (item.fileId != null && item.filename != null) {
                    lifecycleScope.launch {
                        val res = BridgeRepository.downloadOffer(this@MainActivity, item.fileId, item.filename)
                        Toast.makeText(
                            this@MainActivity,
                            res.getOrElse { "Download failed: ${it.message}" },
                            Toast.LENGTH_SHORT
                        ).show()
                    }
                }
            }
            feedContainer.addView(card)
        }
    }
}
