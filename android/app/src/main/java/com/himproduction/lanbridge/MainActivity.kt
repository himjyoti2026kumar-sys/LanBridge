package com.himproduction.lanbridge

import android.Manifest
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.pm.PackageManager
import android.media.MediaPlayer
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.animation.DecelerateInterpolator
import android.view.inputmethod.EditorInfo
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.appcompat.widget.SwitchCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import com.google.android.material.button.MaterialButton
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import com.google.mlkit.vision.documentscanner.GmsDocumentScannerOptions
import com.google.mlkit.vision.documentscanner.GmsDocumentScanning
import com.google.mlkit.vision.documentscanner.GmsDocumentScanningResult
import kotlinx.coroutines.launch

class MainActivity : AppCompatActivity() {

    private lateinit var tvAppTitle: TextView
    private lateinit var tvStatus: TextView
    private lateinit var viewStatusDot: View
    private lateinit var unpairedContainer: ScrollView
    private lateinit var connectedContainer: LinearLayout
    private lateinit var tileSnapNotes: LinearLayout
    private lateinit var tileSendFile: LinearLayout
    private lateinit var tilePullPc: LinearLayout
    private lateinit var offlineBanner: LinearLayout
    private lateinit var tvOfflineMsg: TextView
    private lateinit var etQuickNote: EditText
    private lateinit var feedContainer: LinearLayout

    private lateinit var himSplashOverlay: FrameLayout
    private lateinit var ivHimSplash: ImageView
    private lateinit var splashGlowView: View

    private val splashHandler = Handler(Looper.getMainLooper())
    private var introPlayer: MediaPlayer? = null
    private var splashDismissed = false

    private val notifPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) {}

    private val filePickerLauncher = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) {
            Toast.makeText(this, "Sending losslessly over Wi-Fi…", Toast.LENGTH_SHORT).show()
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

        tvAppTitle = findViewById(R.id.tvAppTitle)
        tvStatus = findViewById(R.id.tvStatus)
        viewStatusDot = findViewById(R.id.viewStatusDot)
        unpairedContainer = findViewById(R.id.unpairedContainer)
        connectedContainer = findViewById(R.id.connectedContainer)
        tileSnapNotes = findViewById(R.id.tileSnapNotes)
        tileSendFile = findViewById(R.id.tileSendFile)
        tilePullPc = findViewById(R.id.tilePullPc)
        offlineBanner = findViewById(R.id.offlineBanner)
        tvOfflineMsg = findViewById(R.id.tvOfflineMsg)
        etQuickNote = findViewById(R.id.etQuickNote)
        feedContainer = findViewById(R.id.feedContainer)

        himSplashOverlay = findViewById(R.id.himSplashOverlay)
        ivHimSplash = findViewById(R.id.ivHimSplash)
        splashGlowView = findViewById(R.id.splashGlowView)

        if (savedInstanceState == null && PairingStore.isIntroEnabled(this)) {
            playHimIntro()
        } else {
            himSplashOverlay.visibility = View.GONE
            splashDismissed = true
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED
            ) {
                notifPermLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
        }

        findViewById<ImageButton>(R.id.btnTopQr).setOnClickListener { startQrPairing() }
        findViewById<ImageButton>(R.id.btnTopSettings).setOnClickListener { showSettingsDialog() }
        findViewById<MaterialButton>(R.id.btnOnboardScan).setOnClickListener { startQrPairing() }
        findViewById<MaterialButton>(R.id.btnReconnectBanner).setOnClickListener {
            if (PairingStore.load(this) != null) {
                LanBridgeService.start(this)
                Toast.makeText(this, "Reconnecting…", Toast.LENGTH_SHORT).show()
            } else {
                startQrPairing()
            }
        }

        tileSnapNotes.setOnClickListener { startDocumentSnap() }
        tileSendFile.setOnClickListener { filePickerLauncher.launch(arrayOf("*/*")) }
        tilePullPc.setOnClickListener { pullFromPcClipboard() }
        findViewById<ImageButton>(R.id.btnSendPhoneClip).setOnClickListener { sendCurrentClipboard() }
        findViewById<ImageButton>(R.id.btnPushNote).setOnClickListener { submitQuickNote() }
        etQuickNote.setOnEditorActionListener { _, actionId, _ ->
            if (actionId == EditorInfo.IME_ACTION_SEND) {
                submitQuickNote()
                true
            } else false
        }

        applyTextOnlyVisibility()
        refreshPairingViews()

        val saved = PairingStore.load(this)
        if (saved != null) {
            LanBridgeService.start(this)
        }

        lifecycleScope.launch {
            BridgeRepository.connected.collect { isOnline ->
                val cfg = PairingStore.load(this@MainActivity)
                viewStatusDot.setBackgroundResource(
                    if (isOnline) R.drawable.bg_dot_online else R.drawable.bg_dot_offline
                )
                offlineBanner.visibility = if (cfg != null && !isOnline) View.VISIBLE else View.GONE
            }
        }

        lifecycleScope.launch {
            BridgeRepository.statusText.collect { status ->
                val cfg = PairingStore.load(this@MainActivity)
                tvStatus.text = if (cfg != null) status else "Not paired"
                tvOfflineMsg.text = status
            }
        }

        lifecycleScope.launch {
            BridgeRepository.feed.collect { items ->
                renderFeed(items)
            }
        }
    }

    override fun onDestroy() {
        splashHandler.removeCallbacksAndMessages(null)
        releaseIntroPlayer()
        super.onDestroy()
    }

    private fun playHimIntro() {
        splashDismissed = false
        himSplashOverlay.visibility = View.VISIBLE
        himSplashOverlay.alpha = 1f
        ivHimSplash.alpha = 0f
        ivHimSplash.scaleX = 0.90f
        ivHimSplash.scaleY = 0.90f
        ivHimSplash.translationY = 18f
        splashGlowView.alpha = 0f
        splashGlowView.scaleX = 0.8f
        splashGlowView.scaleY = 0.8f

        releaseIntroPlayer()
        try {
            introPlayer = MediaPlayer.create(this, R.raw.intro_sound)?.apply {
                setOnCompletionListener { releaseIntroPlayer() }
                start()
            }
        } catch (_: Exception) {}

        ivHimSplash.animate()
            .alpha(1f)
            .scaleX(1f)
            .scaleY(1f)
            .translationY(0f)
            .setDuration(1250L)
            .setInterpolator(DecelerateInterpolator(2.2f))
            .start()

        splashGlowView.animate()
            .alpha(0.75f)
            .scaleX(1.08f)
            .scaleY(1.08f)
            .setDuration(1700L)
            .start()

        himSplashOverlay.setOnClickListener { dismissHimIntro() }
        splashHandler.removeCallbacksAndMessages(null)
        splashHandler.postDelayed({ dismissHimIntro() }, 2400L)
    }

    private fun dismissHimIntro() {
        if (splashDismissed) return
        splashDismissed = true
        splashHandler.removeCallbacksAndMessages(null)
        himSplashOverlay.animate()
            .alpha(0f)
            .setDuration(480L)
            .withEndAction {
                himSplashOverlay.visibility = View.GONE
            }
            .start()
    }

    private fun releaseIntroPlayer() {
        try {
            introPlayer?.stop()
            introPlayer?.release()
        } catch (_: Exception) {}
        introPlayer = null
    }

    private fun refreshPairingViews() {
        val cfg = PairingStore.load(this)
        if (cfg == null) {
            tvAppTitle.text = "LanBridge"
            tvStatus.text = "Not paired"
            unpairedContainer.visibility = View.VISIBLE
            connectedContainer.visibility = View.GONE
        } else {
            tvAppTitle.text = cfg.pcName
            unpairedContainer.visibility = View.GONE
            connectedContainer.visibility = View.VISIBLE
        }
    }

    private fun applyTextOnlyVisibility() {
        val textOnly = PairingStore.isTextOnlyMode(this)
        tileSnapNotes.visibility = if (textOnly) View.GONE else View.VISIBLE
        tileSendFile.visibility = if (textOnly) View.GONE else View.VISIBLE
        val pullLp = tilePullPc.layoutParams as LinearLayout.LayoutParams
        pullLp.marginStart = if (textOnly) 0 else dp(8)
        tilePullPc.layoutParams = pullLp
    }

    private fun showSettingsDialog() {
        val padH = dp(22)
        val padV = dp(12)
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(padH, padV, padH, padV)
        }

        val cfg = PairingStore.load(this)
        if (cfg != null) {
            val peerTv = TextView(this).apply {
                text = "Paired PC: ${cfg.pcName} (${cfg.ip}:${cfg.port})"
                setTextColor(ContextCompat.getColor(this@MainActivity, R.color.him_muted))
                textSize = 13f
                setPadding(0, 0, 0, dp(12))
            }
            container.addView(peerTv)
        }

        val swTextOnly = SwitchCompat(this).apply {
            text = "Text-Only Mode (Hide camera & files)"
            isChecked = PairingStore.isTextOnlyMode(this@MainActivity)
            setTextColor(ContextCompat.getColor(this@MainActivity, R.color.him_text))
            setPadding(0, dp(6), 0, dp(6))
            setOnCheckedChangeListener { _, checked ->
                PairingStore.setTextOnlyMode(this@MainActivity, checked)
                applyTextOnlyVisibility()
            }
        }
        container.addView(swTextOnly)

        val swIntro = SwitchCompat(this).apply {
            text = "HIM Production Intro & Sound"
            isChecked = PairingStore.isIntroEnabled(this@MainActivity)
            setTextColor(ContextCompat.getColor(this@MainActivity, R.color.him_text))
            setPadding(0, dp(6), 0, dp(6))
            setOnCheckedChangeListener { _, checked ->
                PairingStore.setIntroEnabled(this@MainActivity, checked)
            }
        }
        container.addView(swIntro)

        val builder = AlertDialog.Builder(this)
            .setTitle("LanBridge Settings")
            .setView(container)
            .setPositiveButton("Done", null)
            .setNeutralButton("Replay Intro") { _, _ -> playHimIntro() }

        if (cfg != null) {
            builder.setNegativeButton("Unpair PC") { _, _ ->
                BridgeRepository.disconnect()
                BridgeRepository.clearFeed()
                PairingStore.clearPairing(this)
                refreshPairingViews()
                Toast.makeText(this, "Unpaired from ${cfg.pcName}", Toast.LENGTH_SHORT).show()
            }
        }
        builder.show()
    }

    private fun submitQuickNote() {
        val txt = etQuickNote.text.toString().trim()
        if (txt.isEmpty()) return
        lifecycleScope.launch {
            val ok = BridgeRepository.sendClipboardReliable(applicationContext, txt)
            if (ok) {
                etQuickNote.setText("")
                Toast.makeText(this@MainActivity, "Sent to PC clipboard", Toast.LENGTH_SHORT).show()
            } else {
                Toast.makeText(this@MainActivity, "Could not reach PC on Wi-Fi", Toast.LENGTH_SHORT).show()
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
                    refreshPairingViews()
                    LanBridgeService.start(this)
                    Toast.makeText(this, "Paired with ${parsed.pcName}", Toast.LENGTH_SHORT).show()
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
                if (ok) "Sent phone clipboard to PC" else "Could not reach PC on Wi-Fi",
                Toast.LENGTH_SHORT
            ).show()
        }
    }

    private fun renderFeed(items: List<FeedItem>) {
        feedContainer.removeAllViews()
        if (items.isEmpty()) {
            val emptyBox = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                gravity = Gravity.CENTER
                setPadding(dp(16), dp(48), dp(16), dp(24))
            }
            val emptyTitle = TextView(this).apply {
                text = "Bridge ready"
                setTextColor(ContextCompat.getColor(this@MainActivity, R.color.him_text))
                textSize = 15f
                gravity = Gravity.CENTER
            }
            val emptyDesc = TextView(this).apply {
                text = "Press Ctrl+C on Windows to receive text here, or tap a quick tile above."
                setTextColor(ContextCompat.getColor(this@MainActivity, R.color.him_muted))
                textSize = 13f
                gravity = Gravity.CENTER
                setPadding(0, dp(6), 0, 0)
            }
            emptyBox.addView(emptyTitle)
            emptyBox.addView(emptyDesc)
            feedContainer.addView(emptyBox)
            return
        }

        val padH = dp(13)
        val padV = dp(10)
        val gap = dp(8)
        for (item in items) {
            val card = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setBackgroundResource(if (item.isOutgoing) R.drawable.bg_bubble_out else R.drawable.bg_bubble_in)
                setPadding(padH, padV, padH, padV)
                layoutParams = LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                ).apply { bottomMargin = gap }
            }
            val title = TextView(this).apply {
                text = item.title
                setTextColor(
                    ContextCompat.getColor(
                        this@MainActivity,
                        if (item.isOutgoing) R.color.him_accent else R.color.him_green
                    )
                )
                textSize = 11.5f
            }
            val body = TextView(this).apply {
                text = item.subtitle
                setTextColor(ContextCompat.getColor(this@MainActivity, R.color.him_text))
                textSize = 14f
                setPadding(0, dp(4), 0, 0)
            }
            val hint = TextView(this).apply {
                text = if (item.fileId != null) "Tap to save to Downloads/LanBridge" else "Tap to copy"
                setTextColor(ContextCompat.getColor(this@MainActivity, R.color.him_muted))
                textSize = 11f
                setPadding(0, dp(6), 0, 0)
            }
            card.addView(title)
            card.addView(body)
            card.addView(hint)

            card.setOnClickListener {
                if (item.textPayload != null) {
                    val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    cm.setPrimaryClip(ClipData.newPlainText("LanBridge", item.textPayload))
                    Toast.makeText(this, "Copied to clipboard", Toast.LENGTH_SHORT).show()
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

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()
}
