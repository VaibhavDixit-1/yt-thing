package com.ytthing.app.model

import org.json.JSONArray
import org.json.JSONObject

data class PickItem(
    val idx: Int,
    val title: String,
    val durStr: String,
    val playlistTitle: String,
    val area: String,
    val url: String,
    val done: Boolean,
    val skipped: Boolean,
    val part: Int,
    val parts: Int,
    val isChunk: Boolean,
)

data class PlaylistItem(
    val key: String,
    val title: String,
    val area: String,
    val mode: String,
    val daily: Int,
    val targetMin: Int,
    val due: String,
    val days: String,
    val reverse: Boolean,
    val pause: Boolean,
    val watched: Int,
    val total: Int,
    val scheduleDesc: String,
    val eta: String,
    val snoozedUntil: String = "",
    val why: String = "",
)

data class DashboardState(
    val date: String = "",
    val isRestDay: Boolean = false,
    val needsRefresh: Boolean = false,
    val playAllUrl: String = "",
    val playAllCount: Int = 0,
    val playAllDur: String = "",
    val bestUrl: String = "",
    val canUndo: Boolean = false,
    val picks: List<PickItem> = emptyList(),
    val playlists: List<PlaylistItem> = emptyList(),
    val dailyVideos: Int = 6,
    val dailyBudgetMin: Int = 90,
    val restDay: String = "",
    val onComplete: String = "keep",
    val ytdlpVersion: String = "",
    val notes: List<String> = emptyList(),
    val warnings: List<String> = emptyList(),
)

fun parseDashboard(obj: JSONObject): DashboardState {
    val picksArr = obj.optJSONArray("picks") ?: JSONArray()
    val picks = (0 until picksArr.length()).map { i ->
        val p = picksArr.getJSONObject(i)
        PickItem(
            idx = p.optInt("idx"),
            title = p.optString("title"),
            durStr = p.optString("dur_str"),
            playlistTitle = p.optString("playlist_title"),
            area = p.optString("area"),
            url = p.optString("url"),
            done = p.optBoolean("done"),
            skipped = p.optBoolean("skipped"),
            part = p.optInt("part", 1),
            parts = p.optInt("parts", 1),
            isChunk = p.optBoolean("is_chunk"),
        )
    }
    val plArr = obj.optJSONArray("playlists") ?: JSONArray()
    val playlists = (0 until plArr.length()).map { i ->
        val pl = plArr.getJSONObject(i)
        PlaylistItem(
            key = pl.optString("key"),
            title = pl.optString("title"),
            area = pl.optString("area"),
            mode = pl.optString("mode"),
            daily = pl.optInt("daily"),
            targetMin = pl.optInt("target_min"),
            due = pl.optString("due"),
            days = pl.optString("days"),
            reverse = pl.optBoolean("reverse"),
            pause = pl.optBoolean("pause"),
            watched = pl.optInt("watched"),
            total = pl.optInt("total"),
            scheduleDesc = pl.optString("schedule_desc"),
            eta = pl.optString("eta"),
            snoozedUntil = pl.optString("snoozed_until"),
            why = pl.optString("why"),
        )
    }
    val cfg = obj.optJSONObject("config") ?: JSONObject()
    val notesArr = obj.optJSONArray("notes") ?: JSONArray()
    val notes = (0 until notesArr.length()).map { notesArr.optString(it) }
    val warnsArr = obj.optJSONArray("warnings") ?: JSONArray()
    val warnings = (0 until warnsArr.length()).map { warnsArr.optString(it) }
    return DashboardState(
        date = obj.optString("date"),
        isRestDay = obj.optBoolean("is_rest_day"),
        needsRefresh = obj.optBoolean("needs_refresh"),
        playAllUrl = obj.optString("play_all_url"),
        playAllCount = obj.optInt("play_all_count"),
        playAllDur = obj.optString("play_all_dur"),
        bestUrl = obj.optString("best_url"),
        canUndo = obj.optBoolean("can_undo"),
        picks = picks,
        playlists = playlists,
        dailyVideos = cfg.optInt("daily_videos", 6),
        dailyBudgetMin = cfg.optInt("daily_budget_min", 90),
        restDay = cfg.optString("rest_day"),
        onComplete = cfg.optString("on_complete", "keep"),
        ytdlpVersion = obj.optString("ytdlp_version"),
        notes = notes,
        warnings = warnings,
    )
}
