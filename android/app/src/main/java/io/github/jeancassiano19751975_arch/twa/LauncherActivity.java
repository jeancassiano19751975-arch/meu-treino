package io.github.jeancassiano19751975_arch.twa;

import android.content.pm.ActivityInfo;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;

/** Abre o site dentro do Chrome (TWA). Se tem widget na tela, manda o código do widget pro app web. */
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
        // o app vai abrir e pode mudar o treino: atualiza o widget daqui a pouco
        WidgetData.refreshSoon(this);
    }

    @Override
    protected Uri getLaunchingUrl() {
        Uri uri = super.getLaunchingUrl();
        try {
            if (uri != null && getString(R.string.hostName).equals(uri.getHost()) && WidgetData.hasWidgets(this)) {
                return uri.buildUpon().appendQueryParameter("wdg", WidgetData.token(this)).build();
            }
        } catch (Exception ignored) {
        }
        return uri;
    }
}
