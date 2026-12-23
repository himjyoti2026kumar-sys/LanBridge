package com.himproduction.lanbridge

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.os.Bundle
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity

/**
 * Guarantees 1-tap Copy from incoming PC -> Phone notifications on all Android OEMs.
 */
class CopyReceivedClipActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val text = intent?.getStringExtra(EXTRA_TEXT).orEmpty()
        if (text.isNotEmpty()) {
            try {
                val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                cm.setPrimaryClip(ClipData.newPlainText("LanBridge PC", text))
                Toast.makeText(this, "Copied PC text to clipboard!", Toast.LENGTH_SHORT).show()
            } catch (_: Exception) {
                Toast.makeText(this, "Clipboard busy — tap item inside LanBridge", Toast.LENGTH_SHORT).show()
            }
        }
        finish()
    }

    companion object {
        const val EXTRA_TEXT = "extra_pc_clip_text"
    }
}
