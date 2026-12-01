package io.github.jeancassiano19751975_arch.twa;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;

/** Base dos dois tamanhos de widget. O widget só LÊ o resumo; quem grava é sempre o app. */
public abstract class TreinoWidgetBase extends AppWidgetProvider {

    @Override
    public void onUpdate(Context ctx, AppWidgetManager mgr, int[] ids) {
        WidgetData.render(ctx);          // mostra na hora o que já tem guardado
        WidgetData.schedulePeriodic(ctx); // a cada ~15 min busca de novo
        WidgetData.refreshNow(ctx);       // e busca agora
    }

    @Override
    public void onEnabled(Context ctx) {
        WidgetData.schedulePeriodic(ctx);
    }

    @Override
    public void onDisabled(Context ctx) {
        WidgetData.cancelIfNone(ctx);
    }
}
