package com.himproduction.lanbridge

import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch

class ShareReceiverActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (intent?.action != Intent.ACTION_SEND) {
            finish()
            return
        }

        val sharedText = intent.getStringExtra(Intent.EXTRA_TEXT)
        val sharedUri: Uri? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
        } else {
            @Suppress("DEPRECATION")
            intent.getParcelableExtra(Intent.EXTRA_STREAM)
        }

        if (sharedUri != null) {
            val isImage = intent.type?.startsWith("image/") == true
            Toast.makeText(this, "Beaming to PC via LanBridge…", Toast.LENGTH_SHORT).show()
            lifecycleScope.launch {
                val res = BridgeRepository.uploadUri(
                    context = applicationContext,
                    uri = sharedUri,
                    pasteToClipboard = isImage
                )
                val msg = res.getOrElse { "Upload failed: ${it.message}" }
                Toast.makeText(applicationContext, msg, Toast.LENGTH_SHORT).show()
                finish()
            }
        } else if (!sharedText.isNullOrBlank()) {
            lifecycleScope.launch {
                val ok = BridgeRepository.sendClipboardReliable(applicationContext, sharedText)
                Toast.makeText(
                    applicationContext,
                    if (ok) "Sent link/text to PC clipboard!" else "Pair & check PC Wi-Fi first",
                    Toast.LENGTH_SHORT
                ).show()
                finish()
            }
        } else {
            finish()
        }
    }
}
