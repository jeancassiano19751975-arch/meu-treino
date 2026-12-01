package io.github.jeancassiano19751975_arch.twa;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.view.View;
import android.widget.RemoteViews;

import androidx.work.Constraints;
import androidx.work.ExistingPeriodicWorkPolicy;
import androidx.work.ExistingWorkPolicy;
import androidx.work.NetworkType;
import androidx.work.OneTimeWorkRequest;
import androidx.work.PeriodicWorkRequest;
import androidx.work.WorkManager;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Calendar;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.TimeUnit;

/**
 * Tudo do widget "Treino de hoje".
 *
 * Como funciona:
 * 1. O APK cria um código aleatório (32 letras) e guarda só neste celular.
 * 2. Quando o app abre, o código vai junto no endereço (?wdg=...). O app web publica um
 *    RESUMO pequeno em Firestore wdg/&lt;código&gt;: nome do treino de cada dia, nº de exercícios,
 *    minutos e os dias treinados nas últimas 2 semanas.
 * 3. O widget só LÊ esse resumo (sem login). Nunca grava nada nos dados de ninguém.
 */
public final class WidgetData {

    private static final String PREFS = "mt_wdg";
    private static final String PROJECT = "meu-treino-f6629";
    // chave pública do app web (a mesma que já vai no site); não é segredo
    private static final String API_KEY = "AIzaSyCtvP5GwIrkzcXav4udivto6GKSD5A4_sA";
    private static final String SITE = "https://jeancassiano19751975-arch.github.io/meu-treino/";
    private static final String[] DIAS = {"Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"};

    private WidgetData() {
    }

    private static SharedPreferences prefs(Context ctx) {
        return ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    /** Código deste celular. Criado uma vez, com números aleatórios seguros. */
    public static synchronized String token(Context ctx) {
        SharedPreferences p = prefs(ctx);
        String t = p.getString("tok", null);
        if (t != null && t.matches("[a-f0-9]{32}")) return t;
        byte[] b = new byte[16];
        new SecureRandom().nextBytes(b);
        StringBuilder sb = new StringBuilder();
        for (byte x : b) sb.append(String.format(Locale.US, "%02x", x));
        t = sb.toString();
        p.edit().putString("tok", t).apply();
        return t;
    }

    private static int[] ids(Context ctx, Class<?> c) {
        try {
            return AppWidgetManager.getInstance(ctx).getAppWidgetIds(new ComponentName(ctx, c));
        } catch (Exception e) {
            return new int[0];
        }
    }

    public static boolean hasWidgets(Context ctx) {
        return ids(ctx, TreinoWidgetSmall.class).length + ids(ctx, TreinoWidgetMedium.class).length > 0;
    }

    // ---------- agendamento ----------

    private static Constraints net() {
        return new Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build();
    }

    public static void schedulePeriodic(Context ctx) {
        PeriodicWorkRequest r = new PeriodicWorkRequest.Builder(WidgetWorker.class, 15, TimeUnit.MINUTES)
                .build(); // sem exigir internet: redesenha na virada do dia mesmo offline
        WorkManager.getInstance(ctx).enqueueUniquePeriodicWork("wdg-periodic", ExistingPeriodicWorkPolicy.KEEP, r);
    }

    public static void refreshNow(Context ctx) {
        OneTimeWorkRequest r = new OneTimeWorkRequest.Builder(WidgetWorker.class).setConstraints(net()).build();
        WorkManager.getInstance(ctx).enqueueUniqueWork("wdg-now", ExistingWorkPolicy.REPLACE, r);
    }

    /** Depois de abrir o app: busca em 20 s, 2 min e 10 min (dá tempo do app publicar o resumo). */
    public static void refreshSoon(Context ctx) {
        if (!hasWidgets(ctx)) return;
        WorkManager wm = WorkManager.getInstance(ctx);
        long[] delays = {20, 120, 600};
        for (int i = 0; i < delays.length; i++) {
            OneTimeWorkRequest r = new OneTimeWorkRequest.Builder(WidgetWorker.class)
                    .setInitialDelay(delays[i], TimeUnit.SECONDS).setConstraints(net()).build();
            wm.enqueueUniqueWork("wdg-soon-" + i, ExistingWorkPolicy.REPLACE, r);
        }
    }

    public static void cancelIfNone(Context ctx) {
        if (hasWidgets(ctx)) return;
        WorkManager wm = WorkManager.getInstance(ctx);
        wm.cancelUniqueWork("wdg-periodic");
        wm.cancelUniqueWork("wdg-now");
        for (int i = 0; i < 3; i++) wm.cancelUniqueWork("wdg-soon-" + i);
    }

    // ---------- leitura do resumo (só leitura) ----------

    /** Busca o resumo. Devolve true se trouxe dado novo. Nunca grava nada no servidor. */
    public static boolean fetch(Context ctx) {
        String tok = token(ctx);
        String base = "https://firestore.googleapis.com/v1/projects/" + PROJECT
                + "/databases/(default)/documents/wdg/" + tok;
        String body = get(base + "?key=" + API_KEY);
        if (body == null) body = get(base); // se a chave tiver restrição, tenta sem ela
        if (body == null) return false;
        try {
            String j = new JSONObject(body).getJSONObject("fields").getJSONObject("j").getString("stringValue");
            new JSONObject(j); // confere se é um JSON válido antes de guardar
            prefs(ctx).edit().putString("j", j).putLong("ts", System.currentTimeMillis()).apply();
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    private static String get(String url) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(url).openConnection();
            c.setConnectTimeout(10000);
            c.setReadTimeout(10000);
            c.setRequestProperty("Referer", SITE);
            if (c.getResponseCode() != 200) return null;
            StringBuilder sb = new StringBuilder();
            try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream(), StandardCharsets.UTF_8))) {
                String line;
                while ((line = r.readLine()) != null) sb.append(line);
            }
            return sb.toString();
        } catch (Exception e) {
            return null;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    // ---------- desenho ----------

    private static String key(Calendar c) {
        return String.format(Locale.US, "%04d-%02d-%02d", c.get(Calendar.YEAR), c.get(Calendar.MONTH) + 1, c.get(Calendar.DAY_OF_MONTH));
    }

    private static PendingIntent openToday(Context ctx, int req) {
        Intent i = new Intent(ctx, LauncherActivity.class);
        i.setAction(Intent.ACTION_VIEW);
        i.setData(Uri.parse(SITE + "?app=1&tab=hoje"));
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        return PendingIntent.getActivity(ctx, req, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    public static void render(Context ctx) {
        AppWidgetManager mgr = AppWidgetManager.getInstance(ctx);
        int[] small = ids(ctx, TreinoWidgetSmall.class);
        int[] medium = ids(ctx, TreinoWidgetMedium.class);
        if (small.length > 0) mgr.updateAppWidget(small, build(ctx, false));
        if (medium.length > 0) mgr.updateAppWidget(medium, build(ctx, true));
    }

    private static final int[] DOTS = {R.id.d0, R.id.d1, R.id.d2, R.id.d3, R.id.d4, R.id.d5, R.id.d6};
    private static final int[] LABELS = {R.id.l0, R.id.l1, R.id.l2, R.id.l3, R.id.l4, R.id.l5, R.id.l6};

    private static RemoteViews build(Context ctx, boolean medium) {
        RemoteViews v = new RemoteViews(ctx.getPackageName(), medium ? R.layout.widget_medium : R.layout.widget_small);
        v.setOnClickPendingIntent(R.id.wRoot, openToday(ctx, medium ? 2 : 1));

        Calendar now = Calendar.getInstance();
        int dow = now.get(Calendar.DAY_OF_WEEK) - 1; // 0 = domingo (igual ao app)
        String today = key(now);

        JSONObject j = null;
        try {
            String s = prefs(ctx).getString("j", null);
            if (s != null) j = new JSONObject(s);
        } catch (Exception ignored) {
        }

        Set<String> trained = new HashSet<>();
        if (j == null) {
            v.setTextViewText(R.id.wKicker, "MEU TREINO");
            v.setTextViewText(R.id.wName, "Treino de hoje");
            v.setTextViewText(R.id.wMeta, "Toque para conectar o widget");
            v.setViewVisibility(R.id.wDone, View.GONE);
        } else {
            JSONArray tr = j.optJSONArray("tr");
            if (tr != null) for (int i = 0; i < tr.length(); i++) trained.add(tr.optString(i));
            JSONArray days = j.optJSONArray("days");
            JSONObject d = days != null && days.length() == 7 ? days.optJSONObject(dow) : null;
            int ex = d != null ? d.optInt("ex", 0) : 0;
            int min = d != null ? d.optInt("min", 0) : 0;
            String name = d != null ? d.optString("n", "").trim() : "";
            v.setTextViewText(R.id.wKicker, ("Hoje · " + DIAS[dow]).toUpperCase(new Locale("pt", "BR")));
            if (ex > 0) {
                v.setTextViewText(R.id.wName, name.isEmpty() ? "Treino" : name);
                v.setTextViewText(R.id.wMeta, ex + (ex == 1 ? " exercício" : " exercícios") + (min > 0 ? " · ~" + min + " min" : ""));
            } else {
                v.setTextViewText(R.id.wName, name.isEmpty() || name.equalsIgnoreCase("Descanso") ? "Descanso" : name);
                v.setTextViewText(R.id.wMeta, "Dia de descanso");
            }
            boolean done = trained.contains(today);
            v.setViewVisibility(R.id.wDone, done ? View.VISIBLE : View.GONE);
            v.setTextViewText(R.id.wDone, medium ? "✓ Treino concluído" : "✓ Concluído");
        }

        // semana de segunda a domingo (igual à semana do app)
        Calendar c = (Calendar) now.clone();
        int back = (dow + 6) % 7;
        c.add(Calendar.DAY_OF_MONTH, -back);
        int count = 0;
        int acc = ctx.getResources().getColor(R.color.wdgAcc);
        int muted = ctx.getResources().getColor(R.color.wdgMuted);
        for (int i = 0; i < 7; i++) {
            String k = key(c);
            boolean t = trained.contains(k);
            if (t) count++;
            int bg = t ? R.drawable.dot_done : (i == back ? R.drawable.dot_today : R.drawable.dot_off);
            v.setInt(DOTS[i], "setBackgroundResource", bg);
            if (medium) v.setTextColor(LABELS[i], i == back ? acc : muted);
            c.add(Calendar.DAY_OF_MONTH, 1);
        }
        if (medium) {
            v.setTextViewText(R.id.wWeek, j == null ? "" : count == 0 ? "Nenhum treino nesta semana ainda"
                    : count + (count == 1 ? " treino nesta semana" : " treinos nesta semana"));
        }
        return v;
    }
}
