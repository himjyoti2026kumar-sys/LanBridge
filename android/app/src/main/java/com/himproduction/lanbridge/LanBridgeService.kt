package com.himproduction.lanbridge

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.net.Uri
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch

class LanBridgeService : Service() {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onCreate() {
        super.onCreate()
        ensureChannels()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val cfg = PairingStore.load(this)
        val notif = buildForegroundNotification(
            if (cfg != null) "Connected bridge: ${cfg.pcName} (${cfg.ip})"
            else "Open LanBridge to scan your PC QR code"
        )
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            startForeground(NOTIF_ID, notif)
        }

        if (cfg != null) {
            BridgeRepository.onIncomingPcText = { text, fromPc ->
                showIncomingTextNotification(text, fromPc)
            }
            BridgeRepository.onIncomingFileOffer = { fileId, filename, _ ->
                scope.launch {
                    BridgeRepository.downloadOffer(applicationContext, fileId, filename)
                }
            }
            BridgeRepository.connect(applicationContext, cfg)
        }
        return START_STICKY
    }

    override fun onDestroy() {
        BridgeRepository.disconnect()
        scope.cancel()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    private fun ensureChannels() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            val fgChannel = NotificationChannel(
                CHANNEL_FG,
                "LanBridge Active Connection",
                NotificationManager.IMPORTANCE_LOW
            )
            val clipChannel = NotificationChannel(
                CHANNEL_PC_TEXT,
                "Incoming PC Texts & Links",
                NotificationManager.IMPORTANCE_HIGH
            )
            nm.createNotificationChannel(fgChannel)
            nm.createNotificationChannel(clipChannel)
        }
    }

    private fun buildForegroundNotification(text: String): Notification {
        val openIntent = PendingIntent.getActivity(
            this, 0,
            Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val sendClipIntent = PendingIntent.getActivity(
            this, 1,
            Intent(this, QuickSendClipActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            },
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        return NotificationCompat.Builder(this, CHANNEL_FG)
            .setSmallIcon(R.drawable.ic_stat_bridge)
            .setContentTitle("LanBridge — HIM Production")
            .setContentText(text)
            .setOngoing(true)
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .setContentIntent(openIntent)
            .addAction(R.drawable.ic_stat_bridge, "Send Clip → PC", sendClipIntent)
            .build()
    }

    private fun extractFirstUrl(text: String): String? {
        val regex = Regex("https?://[^\\s<>\"']+", RegexOption.IGNORE_CASE)
        return regex.find(text)?.value
    }

    private fun showIncomingTextNotification(text: String, fromPc: String) {
        val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val copyIntent = PendingIntent.getActivity(
            this,
            (System.currentTimeMillis() and 0x7FFF).toInt(),
            Intent(this, CopyReceivedClipActivity::class.java).apply {
                putExtra(CopyReceivedClipActivity.EXTRA_TEXT, text)
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            },
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        val builder = NotificationCompat.Builder(this, CHANNEL_PC_TEXT)
            .setSmallIcon(R.drawable.ic_stat_bridge)
            .setContentTitle("From $fromPc (Copied)")
            .setContentText(text.take(120))
            .setStyle(NotificationCompat.BigTextStyle().bigText(text.take(600)))
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setContentIntent(copyIntent)
            .addAction(R.drawable.ic_stat_bridge, "Copy Again", copyIntent)

        val url = extractFirstUrl(text)
        if (url != null) {
            val openUrlIntent = PendingIntent.getActivity(
                this,
                ((System.currentTimeMillis() + 1) and 0x7FFF).toInt(),
                Intent(Intent.ACTION_VIEW, Uri.parse(url)).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                },
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
            )
            builder.addAction(R.drawable.ic_stat_bridge, "Open Link", openUrlIntent)
        }

        nm.notify(CLIP_NOTIF_ID, builder.build())
    }

    companion object {
        private const val CHANNEL_FG = "lanbridge_fg"
        private const val CHANNEL_PC_TEXT = "lanbridge_pc_text"
        private const val NOTIF_ID = 53318
        private const val CLIP_NOTIF_ID = 53319

        fun start(context: Context) {
            val intent = Intent(context, LanBridgeService::class.java)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                context.startForegroundService(intent)
            } else {
                context.startService(intent)
            }
        }
    }
}
