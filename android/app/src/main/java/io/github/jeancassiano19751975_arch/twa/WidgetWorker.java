package io.github.jeancassiano19751975_arch.twa;

import android.content.Context;

import androidx.annotation.NonNull;
import androidx.work.Worker;
import androidx.work.WorkerParameters;

/** Roda em segundo plano: busca o resumo e redesenha os widgets. */
public class WidgetWorker extends Worker {

    public WidgetWorker(@NonNull Context ctx, @NonNull WorkerParameters params) {
        super(ctx, params);
    }

    @NonNull
    @Override
    public Result doWork() {
        Context ctx = getApplicationContext();
        if (!WidgetData.hasWidgets(ctx)) return Result.success();
        WidgetData.fetch(ctx);
        WidgetData.render(ctx); // redesenha mesmo sem internet (o dia pode ter virado)
        return Result.success();
    }
}
