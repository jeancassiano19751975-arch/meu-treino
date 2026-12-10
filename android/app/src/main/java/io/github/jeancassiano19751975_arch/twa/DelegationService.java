package io.github.jeancassiano19751975_arch.twa;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.media.AudioAttributes;
import android.net.Uri;
import android.os.Build;

import androidx.annotation.NonNull;

/**
 * Notificações do site aparecem como do app (igual ao APK do PWABuilder).
 * Todas vão pro canal "Avisos do treino", que toca o som de anilhas batendo (res/raw/anilhas.ogg).
 * O som de um canal não muda depois de criado, por isso é um canal novo (o antigo ficava com o som padrão).
 */
public class DelegationService extends com.google.androidbrowserhelper.trusted.DelegationService {

    @Override
    public boolean onNotifyNotificationWithChannel(@NonNull String platformTag, int platformId,
            @NonNull Notification notification, @NonNull String channelName) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            String nome = getString(R.string.canalAvisos);
            criarCanal(nome);
            return super.onNotifyNotificationWithChannel(platformTag, platformId, notification, nome);
        }
        return super.onNotifyNotificationWithChannel(platformTag, platformId, notification, channelName);
    }

    private void criarCanal(String nome) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (nm == null) return;
        // mesmo id que a biblioteca do TWA calcula a partir do nome, pra ela usar este canal
        String id = nome.toLowerCase(java.util.Locale.ROOT).replace(' ', '_') + "_channel_id";
        if (nm.getNotificationChannel(id) != null) return;
        NotificationChannel canal = new NotificationChannel(id, nome, NotificationManager.IMPORTANCE_HIGH);
        Uri som = Uri.parse("android.resource://" + getPackageName() + "/" + R.raw.anilhas);
        canal.setSound(som, new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_NOTIFICATION)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                .build());
        canal.enableVibration(true);
        canal.setVibrationPattern(new long[]{0, 200, 100, 200});
        nm.createNotificationChannel(canal);
    }
}
