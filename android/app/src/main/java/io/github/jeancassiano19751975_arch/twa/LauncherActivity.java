package io.github.jeancassiano19751975_arch.twa;

import android.content.pm.ActivityInfo;
import android.os.Build;
import android.os.Bundle;

/** Abre o site dentro do Chrome (TWA), igual ao APK do PWABuilder. */
public class LauncherActivity extends com.google.androidbrowserhelper.trusted.LauncherActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        // Em Android 8.0 e antes, fixar a orientação com fundo transparente fecha o app (bug do Bubblewrap #496).
        if (Build.VERSION.SDK_INT > Build.VERSION_CODES.O) {
            setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT);
        } else {
            setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED);
        }
    }
}
