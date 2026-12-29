# CatCam 餵食機 API

這是一個 Python + FastAPI 後端，讓公眾透過用途單一、設有速率限制的 endpoint
「餵貓」。SvelteKit 前端只會與**這個服務**通訊；Home Assistant token 只留在
後端，永遠不會送到瀏覽器。

```
觀眾瀏覽器 → SvelteKit → 呢個後端 → HA REST API → Roll Roll 或花生餵食機
```

## 內置規則

- 憑連結使用，毋須登入。
- Admin 設定 **120–240 分鐘** cooldown（預設 **120 分鐘**）；Roll Roll 與花生各自倒數，但沿用同一分鐘數。
- 開放時間：香港時間 **07:00–23:59**。
- Roll Roll 固定份量 **10 g**；花生使用 Gemini 2 **1 號糧倉，每次 1 份**。
- 每個 IP 防洗版；這只阻止重複轟炸 endpoint，不是餵食配額。
- `last_fed_at` 與 Admin 選擇的 `cooldown_minutes` 保存在 **SQLite state**，重啟後
  仍會保留限制。公開 `/feed`、主人強制餵食 `/admin/feed`、排程自動餵食及 PetKit
  外部出糧都會更新最後餵食時間。`/admin/feed` 可繞過進行中的 cooldown，但成功
  出糧後會重新開始目前 cooldown；只有
  `/admin/feed-test` 不會改動倒數。
- `fed_today`（顯示為「訪客餵食咗」／`Fed by visitors`）**只計公開訪客餵食**；
  所有 Admin 通道餵食均刻意排除。

## Preview 模擬模式

`PREVIEW_MODE=true` 專供 Preview 環境。服務使用獨立工作目錄、port
`8081` 及 SQLite，並在 systemd 明確覆寫 `HA_URL`、`HA_TOKEN`、Telegram token
為空。lifespan 會啟動自動私隱、罐頭預約與自動餵食排程，不會啟動 HA polling、buffer、recorder、
highlights、feedwatch 或 streamwatch。

Preview 的 `/feed`、`/pets/peanut/feed`、`/admin/feed`、`/admin/feed-test` 和 scheduler 會直接在 Preview
DB 建立模擬 `feed_log`／`feed_event`，永遠不呼叫 `ha.dispense()`。`/status` 回傳
`preview_mode: true` 供 Frontend 顯示永久警告；`/admin/history` 亦只讀 Preview
事件。Production 預設 `PREVIEW_MODE=false`，行為維持不變。

### 貓在別房（Preview 及正式版）

- [x] 雙鏡頭與單鏡頭 Admin 均可逐層切換。使用簽署的 `PATCH /admin/fasting` 或 `PATCH /pets/peanut/admin/fasting`，傳入 `{"cats_away":true}` 開啟，傳入 `false` 解除。樓下與樓上分別用 `state` 的 `cats_away`、`cats_away_peanut`，與原有禁食狀態獨立。
- [x] 開啟後顯示通用提示圖，保留直播，訪客餵食回傳 403，自動出糧暫停。解除後仍遵守禁食與原有倒數，60 分鐘寬限期內可能補餵。Admin 手動操作仍可使用。
- [x] 390 px 驗證兩層開啟、切換鏡頭及解除。修正切換時公告讀取空狀態引致畫面停止更新的問題。
- [x] 2026-12-24 已部署正式版。兩層直播在線，兩個開關預設關閉。部署前後 `feed_event`、`feed_log`、`state` 內容一致。

## API 路徑

| 方法 | 路徑 | 用途 |
| ------ | ---------------- | ------------------------------------------------------- |
| GET | `/status` | 回傳現在能否餵食、下次餵食時間、開放時段、今日訪客餵食次數、`ha_online`、`stream_online`、`announcement` 及 `auto_feed_windows`。 |
| POST | `/feed` | 嘗試餵食；後端先檢查開放時間及 cooldown，再呼叫 HA。 |
| GET | `/pets/peanut/status` | 花生獨立倒數、今日訪客餵食次數及新機／串流狀態。 |
| POST | `/pets/peanut/feed` | 公開餵花生；同樣檢查開放時間、獨立 cooldown、防洗版、新機及直播狀態，使用 1 號糧倉 1 份。 |
| GET | `/pets/peanut/activity` | 花生餵食機的動態。 |
| GET | `/pets/peanut/recordings` | 花生餵食機的錄影片段。 |
| POST | `/admin/feed` | HMAC 簽署的強制餵食，可繞過 cooldown 及開放時間；成功後重新開始公開 cooldown。 |
| GET / POST | `/pets/peanut/admin/{action}` | 花生獨立 Admin：`feed`、`feed-test`、`wet-food`、`wet-food-reservation`、`wet-food-reservation/cancel`、`fasting`、`fasting/clear`、`auto-feed`、`history`；HMAC 必須簽署完整路徑。 |
| POST | `/admin/feed-test` | HMAC 簽署的模擬餵食。真正出糧以測試完整 pipeline，但不影響公開 cooldown 或「訪客餵食咗」次數。 |
| POST | `/admin/wet-food` | HMAC 簽署的餵罐罐紀錄。重新開始公開 cooldown，但不呼叫 HA、不出乾糧、不錄影。 |
| GET / POST | `/admin/wet-food-reservation` | HMAC 簽署。列出預約；或儲存指定香港日期、同日 15–120 分鐘的罐頭餐時段。 |
| POST | `/admin/wet-food-reservation/cancel` | HMAC 簽署。取消指定日期的預約。 |
| POST | `/admin/announcement` | HMAC 簽署。設定公告文字；傳入 `""` 可清除公告。 |
| POST | `/admin/cooldown` | HMAC 簽署。保存 120–240 的整數分鐘並立即重新計算現有倒數。 |
| POST | `/admin/auto-feed` | HMAC 簽署。設定同日、結束最遲 `22:59` 的 `HH:MM-HH:MM` 自動餵食安全網時段清單。 |
| POST | `/admin/fasting` | HMAC 簽署。開啟禁食模式及暫停自動餵食安全網。 |
| POST | `/admin/fasting/clear` | HMAC 簽署。解除禁食模式。 |
| GET | `/admin/feed-events` | HMAC 簽署。按 `pet_id` 及 `offset` 每頁查 20 筆餵食事件，供事後更正。 |
| POST | `/admin/feed-event-eaters` | HMAC 簽署。以 `event_id`、明確的 `eater_ids` 陣列更正進食貓；`restore_default: true` 可還原來源貓的預設歸類。 |
| GET | `/admin/history` | HMAC 簽署。直接讀取 PetKit 今日出糧紀錄，不是本網站自己的 log。 |
| GET | `/recordings` | 公開。列出本星期的 60 秒餵食影片，包括檔名及時間。 |
| GET | `/activity` | 公開。回傳 Roll Roll 今日兩階段餵食動態（`fed_at`、`clip`、`clip_ready_at`）。 |

樓上／樓下的 `auto_feed_windows`、`auto_feed_handled`、`auto_feed_pending`、
`fasting`、Admin 出糧標記及 `wet_food_reservation.pet_id` 分開保存。
樓下原有 state key 及舊預約資料保留為 `roll_roll`。兩邊共用 Cooldown 分鐘數及公告；
每邊用自己的 `last_fed_at` 計算倒數。Preview 不呼叫 Home Assistant；正式版已於
2026-12-21 部署雙貓後端。
| GET | `/health` | 服務存活檢查。 |

`POST /feed` 成功時回傳 `200`；不在開放時間回傳 `403`；cooldown 或洗版回傳
`429`；HA 無法連線則回傳 `502`。

`feed_log` 及 `feed_event` 新增 `pet_id`，舊資料遷移時預設為 `roll_roll`。
`state.last_fed_at` 保留給 Roll Roll；花生使用 `state.last_fed_at_peanut`。
花生的 App／機身／排程出糧由獨立 `times_dispensed` 計數偵測，動態及錄影歸花生，
不更新 Roll Roll 倒數或 5 小時冇食提醒。花生錄影存於 `recordings/peanut/`；
新機使用獨立 go2rtc 服務及 buffer，避免重啟 Roll Roll 直播。
Preview 已驗證模擬出糧與資料隔離；真機出糧、事件及錄影仍待正式受控驗收。

每筆 `feed_event.pet_id` 永遠表示**哪部餵食機出糧**；`feed_event_eater` 每行
記一隻歸屬進食貓的 `pet_id`，一筆事件可有多隻貓。`basis=default` 只是按出糧機
推定，`basis=admin` 是 Admin 事後標記。API 的 `eaters` 和 `eater_basis` 直接來自
關聯表；鏡頭今日次數亦按 `eaters` 計算。更正會更新 `eater_updated_at`，並在
`feed_event_eater_change` 保存前後 ID 清單、時間及 Admin IP；舊
`feed_event_eater_audit` 與 `eater_mode` 保留作相容紀錄，並非進食統計依據。
更正不新增 `feed_log`／`feed_event`，不改動影片、出糧來源、兩隻貓的 Cooldown
或兩隻貓各自的 5 小時提醒。為保留日後統計的依據，舊 `feed_event` 不再隨 7 日
影片刪除，只清除過期影片連結。
部署前已被舊清理程式刪掉的歷史事件不會自動重建；更正功能只適用於資料庫現存事件。

### 明確記錄進食貓

舊 `eater_mode=other` 只因當時得花生和 Roll Roll 兩隻貓才有唯一答案。
已改用 `feed_event_eater` 關聯表，逐筆存
`feed_event_id` 與歸屬的 `pet_id`；一筆餵食事件可對應一隻或多隻貓。
另保留歸屬依據（預設推定或 Admin 親自更正），避免把未觀察的預設值當成確證。
餵食機／出糧來源仍獨立保留，進食歸屬的修改不應改動出糧、錄影或 Cooldown。

- [x] 先備份正式 DB，在 Preview 做可重跑的遷移：舊 `source` 轉成來源貓，
      `other` 轉成目前唯一的另一隻貓，`both` 轉成兩筆進食貓關聯；核對事件與歸屬總數。
- [x] 調整 `/activity`、Admin 更正 API、鏡頭右上角統計及審計紀錄，直接讀寫明確的
      進食貓 ID；Admin 改用可選多隻貓的介面，不再推斷「另一隻」。
- [x] 核對兩隻貓的歷史更正及今日次數後，在正式版遷移。第三隻貓的
      餵食機、鏡頭與名稱設定日後另行加入；進食歸屬已毋須用「另一隻」推算。

`POST /admin/feed`、`/admin/feed-test`、`/admin/wet-food`、
`/admin/wet-food-reservation`、`/admin/wet-food-reservation/cancel`、
`/admin/announcement`、`/admin/cooldown`、`/admin/auto-feed`、`/admin/fasting`、
`/admin/fasting/clear`、`GET /admin/feed-events`、`POST /admin/feed-event-eaters`
及 `GET /admin/history` 都是秘密通道解鎖後使用的
endpoints。用戶需要連按 logo 5 次並輸入 `ADMIN_TOKEN`。每個請求都必須以
`ADMIN_TOKEN` 對 `{METHOD}:{PATH}:{timestamp}` 產生 HMAC-SHA256 簽署，timestamp
亦必須在 `ADMIN_SIG_WINDOW_SECONDS` 範圍內；詳見 `app/main.py` 的
`verify_admin_signature()`。明文密碼不會經網絡傳送。

`/admin/feed` 及 `/admin/feed-test` 都會跳過 cooldown／開放時間檢查，並寫入
`feed_log`。真正的 `/admin/feed` 會更新公開 `last_fed_at`；`/admin/feed-test`
則刻意保持不變。兩者都不會計入 `fed_today`，並以 `ip` 欄位前綴區分：

- `admin:<ip>`：`/admin/feed`，主人真正的「無視當刻限制立即餵食」；出糧後
  重新開始完整公開倒數。
- `admin_test:<ip>`：`/admin/feed-test`，按需要測試真實出糧 pipeline（呼叫 HA
  及觸發錄影），但不會被當成真正強制餵食或訪客餵食。
- `admin_wet_food:<ip>`：`/admin/wet-food`，主人親手提供的真實一餐。由於沒有
  乾糧離開餵食機，所以 `amount=NULL`；它會重新開始公開 cooldown，但不計入
  訪客次數。
- 沒有前綴：訪客真正呼叫 `/feed`。

`count_feeds_today()`（「訪客餵食咗」統計）會排除所有 Admin 前綴。

### 動態 cooldown

`state.cooldown_minutes` 保存秘密通道目前選擇的整數分鐘；有效範圍是 120–240。
DB 未有這個 key 時，才 fallback 到 `.env` 的 `COOLDOWN_MINUTES`。`next_feed_at`
不會寫入 DB，而是每次由 `last_fed_at + cooldown_minutes` 再配合公開時段即時計算。
因此 Admin 修改後現有倒數立即延長或縮短，其他訪客最遲在下一次 15 秒 `/status`
poll 看見新值。

`/admin/cooldown` 與公開 feed lock、自動餵食 scheduler lock 共用固定鎖順序，避免
儲存設定同一刻剛好有人餵食或自動時段結束時混用新舊值。Frontend 的百位／十位／
個位選擇器只負責 UX；Backend 仍會拒絕 `119`、`241`、boolean、小數及文字。

`/admin/history` 完全不讀取本網站的 `feed_log`。它會查詢 Home Assistant
history API 內 PetKit 裝置的 `times_dispensed` counter。無論出糧由網站、
PetKit App、機身按鈕或自動排程觸發，每次真實出糧都會令 counter 增加；本地
午夜則重設為 0。history 中每次數值增加代表一次餵食事件，時間使用該次狀態改變
的 HA `last_changed`。本網站 log 只知道經網站觸發的餵食，所以 PetKit counter
才是裝置實際出糧的資料來源。詳見 `app/ha.py` 的 `get_feed_history()`，當中有兩個
不明顯的細節：

- HA history endpoint 每次只會回傳由請求時段起點計起的少量 rows，因此程式會
  以小段時間向後查詢，而不是一次查詢整個大範圍。
- PetKit integration 亦提供 `image.*_last_feed_event`，其 state 的確是事件
  timestamp，看似可直接使用；但它要等待裝置上傳 snapshot，可能延遲數分鐘至
  數小時。`times_dispensed` 只是沒有附圖的數字，真實出糧後數秒便會更新。實測
  手動餵食約 6 秒後 counter 已增加，但 `last_feed_event` 仍落後超過 1 小時。

### 一次性罐頭餐預約（已於 Preview 驗證）

`wet_food_reservation` 保存指定日期、開始／結束、狀態及取消原因；同日只容許一筆 `scheduled`。公開 `/status` 及 `/feed` 在 `開始時間 − 目前 cooldown` 至時段結束期間回傳 `wet_food_reserved`，`next_feed_at` 取原有公開規則與預約結束中較遲的時間。建立時如 `last_fed_at + cooldown > 開始時間`，回傳 `422 invalid_wet_food_reservation`，訊息列出最早可開始時間。

`/status.seconds_until_wet_food` 專供前端顯示餐前倒數，更新預約開始時間會即時重算；進入預留時段後 `wet_food_in_window=true`，前端使用 `seconds_until_wet_food_end` 倒數至時段結束。`next_feed_at`／`seconds_until_next` 仍表示公開出乾糧最早時間，唔會混用。

自動餵食時段若與餐前禁糧期／預留時段重疊，當日跳過並寫入 `auto_feed_skip_log`，同時維持原有 `auto_feed_handled` 去重。按餵罐罐可提早完成；時段結束未餵則恢復公開規則並 Telegram 通知。Admin 強制出糧、模擬出糧及裝置偵測到的 PetKit 出糧會取消有效預約；PetKit 出糧會 Telegram 通知。5 小時提醒保留，預約有效時加上「RollRoll等下食罐罐」。Preview 無 Telegram 憑證，通知不會外送。

預約通知的逐字訊息範本及不發通知的情況，見[主 README 的「預留罐頭餐的 Telegram 訊息」](../README.md#預留罐頭餐的-telegram-訊息)。

## 餵食影片錄影

`app/recorder.py` 每 10 秒在背景查詢一次，使用與 `/admin/history` 相同的
`times_dispensed` 信號。每次真實出糧，它都會從下述 pre-roll buffer 拼接一段
影片。這項功能**不只綁定 `/feed` 或 `/admin/feed`**；它直接監察 HA 出糧
counter，因此任何真實出糧都會觸發，包括訪客按網站按鈕、主人 Admin 強制餵食、
PetKit App、餵食機機身按鈕及 PetKit 自己的排程。如果 `/feed` 在 HA 真正出糧前
已失敗（例如回傳 `502`），counter 不會改變，亦不會錄影。

沒有 CatCam pending marker 的 counter 增加會標記為 `source="petkit"`，代表無法
再細分的 PetKit App／機身按鈕／PetKit 排程，並以偵測時間更新 `last_fed_at`，但不會
新增 `feed_log`。counter 每 10 秒檢查一次，所以這類 cooldown anchor 最多比實際
出糧遲約 10 秒。`/admin/feed-test` 會先建立一次性 `admin_test_pending` marker；
recorder 消耗後仍建立餵食動態及影片，但刻意不更新 cooldown。HA 出糧失敗時 marker
會立即清除，避免誤標下一次真正的 PetKit 外部出糧。

影片保存在 `recordings_dir`（預設 `./recordings`），以 7 日滾動方式保留；每次
新增影片時會刪除最舊檔案。影片毋須驗證即可公開存取：`GET /recordings` 提供 JSON
清單，實際靜態檔案由 Caddy 透過 `/clips/*.mp4` 提供，不經這個後端。

**不明顯的細節：** go2rtc 的限時匯出（`/api/stream.mp4?...`，供下述 fallback
使用）是 fragmented MP4，亦即 WebSocket／MSE 串流所用格式。直接放入
`<video src>` 可能無聲地永遠載入失敗：`readyState` 停在 `0`，沒有 error event，
看起來像網絡緩慢而非格式問題。解決方法是在下載後立即 remux：
`ffmpeg -i raw -c copy -movflags +faststart final.mp4`。這是無損處理，60 秒影片
約需 0.4 秒。下載時先使用 `.part` 副檔名而非 `.mp4`，即使下載或 remux 中途
崩潰，公開清單亦不會出現未完成檔案。

## 預錄緩衝（pre-roll buffer）

**「Pre-roll」與「24/7 buffering」不是兩個替代方案：pre-roll 是目的，持續
buffering 是唯一能達成它的方法。** Pre-roll 代表最終影片包含觸發前的畫面，
例如 Roll Roll 跑向食碗，而不只是已經在吃。觸發發生後才開始錄影，已經無法回到
過去；如果那段時間沒有預先被記錄，不論觸發邏輯有多快，畫面都已消失。要在收到
觸發時取得「過去」，只能在觸發出現前已持續把畫面錄入滾動窗口，之後再向前拼接，
沒有方法可以避開 24/7 buffering。

| 項目 | 舊方案：觸發後匯出 | 新方案：pre-roll buffer |
|---|---|---|
| 開始錄影時間 | 收到出糧信號後才開始 | 任何觸發出現前已 24/7 持續運行 |
| 能否看到貓咪跑過來 | 不能；開始錄影時通常已經在吃 | 可以；拼入 `T` 之前的畫面 |
| 影片內容 | 只有 `[T, T + recording_seconds]` | `[T - pre_roll_seconds, T + post_roll_seconds]` |
| 額外恆常負載 | 沒有；未觸發時閒置 | 一個長期運行的 `ffmpeg -c copy` process（約 0% CPU，毋須重新編碼） |
| 磁碟 | `recordings/` 內只有完成影片 | 完成影片加小型滾動 `buffer/`（約 3 分鐘片段、數百 MB） |
| 尚未準備好時 | 不適用 | fallback 至舊有觸發後匯出，確保餵食事件不會完全沒有影片 |

### 時間軸

```
buffer.py — 持續錄影、-c copy、5 秒片段、長期運行
════════════════════════════════════════════════════════════════════▶ 時間
                              │
                 ┌────────────┴────────────┐
                 │  真實按下按鈕             │
                 │  （HA/PetKit 延遲：約 6–27 秒）│
                 └────────────┬────────────┘
                              │
                              ▼
                 T  ← recorder.py poller 在此偵測到出糧
                              │
        ┌─────────────────────┼─────────────────────────────────────┐
        │                     │                                     │
   T - pre_roll_seconds       │                       T + post_roll_seconds
   （影片由此開始；          │                       （影片在此結束；recorder.py
    畫面已在 buffer 中，     │                         以 asyncio.sleep() 等待
    毋須等待）               │                         這個時間真正到達）
        │                     │                                     │
        └─────────────────────┴─────────────────────────────────────┘
                   最終影片 = concat(segments) → trim →
                   「Roll Roll 跑過來」→「Roll Roll 食緊」
```

最終影片左半段（`T - pre_roll_seconds` 至 `T`）直接取自觸發前已寫入 buffer 的
片段，毋須等待。右半段（`T` 至 `T + post_roll_seconds`）在偵測當刻尚未發生，
因此 `recorder.py` 必須等待這段時間完結，才能開始組合影片。

### 處理流程逐步說明

1. **持續錄影（`buffer.py`，長期運行）。** 一個長期存在的 `ffmpeg -c copy`
   process 拉取 `petkit_h264` 直播，把它寫成滾動的 5 秒片段放入 `buffer_dir`，
   並刪除早於 `buffer_window_seconds` 的內容（預設 180 秒，即 3 分鐘）。這一步
   令系統有機會取得「過去」。
2. **偵測觸發（`recorder.py` poller）。** 每 10 秒檢查 HA 出糧 counter；數值
   增加時記錄偵測時間 `T`。由於 HA／PetKit 來回同步，這通常已比真正按掣遲數秒。
3. **等待 post-roll 時段真正發生。** 影片需要包含直到 `T + post_roll_seconds`
   的畫面，但這段內容在偵測時尚不存在。背景 task 會先執行
   `asyncio.sleep(post_roll_seconds)` 再繼續；這是非阻塞等待，不影響其他請求。
4. **選取覆蓋 `[T - pre_roll_seconds, T + post_roll_seconds]` 的片段。**
   `buffer.segments_covering()` 會選取所有與該時段重疊的 5 秒片段。
5. **無損拼接。** `ffmpeg -f concat -c copy` 把選取片段接成連續串流，使用與每週
   精華相同的方法，毋須重新編碼。
6. **精準裁剪。** 第 5 步的拼接串流由第一個重疊片段的起點開始，不一定剛好是
   `T` 前 `pre_roll_seconds`。第二次處理以
   `ffmpeg -ss <offset> -i concat.mp4 -t <pre_roll_seconds + post_roll_seconds> -c copy final.mp4`
   裁至指定範圍。由於仍是 `-c copy`，只能在 keyframe 而非任意 frame 切割；目前
   GOP 設定（`-g 50`、約 27.5 fps）的準確度約為 **±1.8 秒**，遠比 5 秒片段網格
   精準，而且沒有重新編碼成本。
7. **保存及發布。** 結果寫入 `recordings_dir`；超過 `recording_retention_days`
   的舊影片會被清理。影片隨即出現在 `GET /recordings`，並可從
   `/clips/<filename>.mp4` 播放。
8. **Fallback。** 若 buffer 沒有覆蓋所需時段的內容，例如服務剛重啟、buffer
   尚未填滿，第 4 步會回傳空結果。程式會跳過整個拼接流程，改用原本的 go2rtc
   限時匯出，產生沒有 pre-roll 的普通觸發後影片，而不是完全沒有影片。

透過 HA history API 實測，真正出糧至後端知道事件之間確有 HA／PetKit 雲端
同步延遲：App 手動餵食約 6 秒，自動排程約 27 秒。因此第 2 步不能只靠「更快
觸發」解決；信號到達前，貓咪可能已經走到食碗。

**不明顯的細節：** ffmpeg 的 `-strftime 1` 檔名使用*被啟動 process 的系統
時間*，不是 Python 的 `datetime.now(tz())`。`go2rtc.service` 有設定
`Environment=TZ=Asia/Hong_Kong`，但 `catcam.service` 沒有，而 CT 系統時間是
UTC。因此啟動 buffer ffmpeg subprocess 時，必須明確傳入 `TZ=Asia/Hong_Kong`
（`asyncio.create_subprocess_exec` 中的 `env={**os.environ, "TZ": ...}`）。否則
`segments_covering()`／`_cleanup_old()` 以香港時間解析檔名時，會把檔案看成落後約
8 小時；所有片段立即被判定早於 `buffer_window_seconds`，在 5 秒內被刪除，令
buffer 無論運行多久都只剩一個近乎空白的檔案。

## 自動私隱模式

Admin 可新增多個每週重複時段，分別套用至樓上連小鏡頭、只限小鏡頭、樓下或全部。使用香港時間，按開始日選星期（星期一為 0，星期日為 6）。例如星期五 23:00 至 07:00 包含星期五 23:00，於星期六 07:00 結束。開始和結束不能相同。

- 手動鎖與自動時段獨立。只要仍有手動鎖或任何適用時段，鏡頭就保持黑屏。解除手動鎖不會跳過時段。修改或停用時段會即時重新判斷。
- 主鏡頭鎖定會沿用私隱模式規則，暫停該層的訪客餵食、直播和新錄影。只鎖小鏡頭不影響樓上主鏡頭。Preview 不控制正式版，亦不可解除正式版封鎖。
- SQLite 的 `state` 表以 `camera_privacy_v1` 為鍵，保留手動清單、時段、上次生效的自動清單及版本。啟動時先核對當前時段，之後由後端定時核對，無需 Admin 開着網頁。
- 公開 `GET /privacy` 不提供作息資料。Admin 使用簽署的 `GET /admin/privacy/schedule` 及 `POST /admin/privacy/schedule/{revision}`，後者簽署時在路徑後附加冒號和原始請求內容的 SHA-256 十六進位摘要。舊版本儲存會收到 HTTP 409，須重新讀取核對。

## 每週精華影片

香港時間逢星期日 00:00，`app/highlights.py` 會整理剛過去星期日至星期六的錄影。每日為 Roll Roll 和花生各選最早一段有效錄影，按檔名的香港時間由早到晚合併，每週最多 14 段。

- 同時掃描 `recordings/` 及 `recordings/peanut/`，按 `feed_event.clip` 對照 `feed_event_eater`。以合併時的進食更正為準。沒有對應紀錄的舊片按原鏡頭歸屬。
- 同一段共食影片如同時是兩隻貓當日首段，只播放一次。若其中一隻已有更早錄影，共食影片仍可作為另一隻的首段。
- 私隱模式或餵罐罐沒有錄影，不佔名額。檔案遺失、沒有影格或 FFmpeg 解碼失敗，會順延至該貓當日下一段。全日無片便跳過該貓，整週無片不輸出。
- 逐段驗證後用 FFmpeg 直接拼接，保留原片幀率。輸出影格總數必須與所選片段相符。成功才發佈到私人目錄 `highlights_dir/highlight_<start>_to_<end>.mp4`（預設 `./highlights`），已有同名成片不會覆寫。
- 精華沒有公開路由或前端介面。可用 `pct pull` 和 `scp` 取回。合併錯誤會記入日誌，下一週照常執行。

## HA 連線檢查

`app/ha.py` 每 15 秒在背景查詢 `{HA_URL}/api/`，與餵食請求互相獨立，並把結果
cache 在 `is_online()`。`GET /status` 會以 `ha_online` 回傳結果；HA 斷線時，
`can_feed`／`reason` 會覆寫成 `false`／`"ha_offline"`。因此 HA 真正無法連線後
約 15 秒，前端便會停用餵食按鈕及顯示「餵食機離線」，而不是等訪客按下才收到
`502`。真正 HA 故障亦會同時中斷相機，因為 go2rtc 上游 WHEP 同樣經過 HA；
詳見根目錄 README 的 `feed-ha-offline.png` 截圖。

## Admin 全站在線數

前端每 15 秒讀取 `/status` 或 `/pets/peanut/status` 時，若頁面在前景，會附上一個
瀏覽器產生的 UUID。`app/presence.py` 只在記憶體保留最近 45 秒的 UUID，
同一瀏覽器開多個分頁仍只計一次。離開或切到背景後，逾時會自動移除。
`GET /admin/online` 要求與其他 Admin API 相同的 HMAC 簽署，只回傳數量；
不保存 IP、不新增資料表。重啟後計數重新累積。這是活躍瀏覽器的估算，
並非可驗證的真人數；舊版網頁要重新載入後才會參與計數。

## 串流看門狗（`stream_offline` 及自動修復）

`ha_online` 只能回答「HA 能否連線」，但最常見的故障剛好相反：HA 保持在線，
亦繼續把相機狀態報成 `streaming`，但 **PetKit 雲端 WHEP session 已無聲中斷**，
再沒有畫面流入。`app/streamwatch.py` 以獨立存活信號補上這個缺口。

它透過 **24/7 pre-roll buffer**（`app/buffer.py`）判斷直播是否正常。有畫面時，
ffmpeg 會持續寫出包含數據的約 5 秒片段；`stream_online()` 只需檢查最新片段是否
高於最低 bytes，而且 mtime 是否夠新（小於 `stream_stale_seconds`，預設 30 秒）。
最低 bytes 很重要：go2rtc 仍在線但沒有上游畫面時，ffmpeg 會重連並不斷製造 mtime
很新但近乎空白的片段；若把它們計算在內，系統會錯誤判定為在線。因此少於
`buffer_min_segment_bytes`（20 KB）的片段不算有效。

`GET /status` 會回傳 `stream_online`。餵食機正常但串流停滯時，`can_feed`／
`reason` 會在 `ha_offline` 檢查後覆寫為 `false`／`"stream_offline"`，停用公開
餵食按鈕；看不到貓咪時便不開放餵食。

背景 loop 每 15 秒亦會執行**自動修復**。任一鏡頭中斷持續超過
`stream_recover_after_seconds`（預設 75 秒）後，它會執行與 `my-homelab` skill
內 `scripts/fix-catcam-stream.sh` 相同的流程：重新載入 PetKit integration
（`ha.reload_petkit(pet_id)`，按故障鏡頭選取 HA 相機 entity）、等待 25 秒；若串流仍未恢復，才重啟該鏡頭的 go2rtc。兩部鏡頭同時斷流時，
60 秒內共用一次 PetKit 整合重新載入，避免重複呼叫；各自重啟自己的串流服務。之後會等待
`stream_recover_cooldown_seconds`（預設 300 秒）才可再次嘗試，避免真正雲端
故障時不斷轟炸。設定 `stream_auto_recover=false` 可只保留偵測，不自動修復。

### 樓下第三階段與結果監察

正式環境可設定 `DOWNSTAIRS_CAMERA_RECOVERY=true` 啟用，預設關閉。只操作樓下 `switch.zhi_ma_guan_jia_camera`。樓上、旁邊鏡頭及 Preview 不會執行這個開關動作。

- 第二階段送出重啟要求後等 90 秒。相同斷流仍持續、私隱狀態未變、鏡頭確認開啟時才關閉，等 15 秒後開返。關閉指令逾時亦會嘗試開返。
- 先在 SQLite `state.camera_recovery_roll_roll_v1` 記下待補開狀態。開啟未確認會重試，服務重啟後仍可補開。私隱期間暫緩補開。
- 每 15 秒檢查有效影片片段，記錄首次收到畫面的秒數及 180 秒後的在線狀態。私隱介入會另行標記。期間暫停下一輪樓下軟件修復，樓上共用的 PETKIT 整合仍可能因樓上斷流而重新載入。
- 同一輪最多關閉一次。連續 5 分鐘有畫面才解除鎖定，兩次關閉最少相隔 1 小時。原有 Telegram 斷流和恢復通知繼續運作。
- 查看歷次結果可執行 `journalctl -u catcam --grep='roll_roll stage3'`。最新結果保留在上述 SQLite 鍵。畫面恢復時間只代表觀察結果，不能證明恢復原因。

**毋須 sudo 重啟 go2rtc：** CT 沒有 `sudo`。後端以非特權 `catcam` user 運行，
只會 `touch` 對應鏡頭、自己擁有的 trigger file；由 root 運行的 systemd **path unit**
監察檔案並執行 `systemctl restart go2rtc`（樓下）或
`systemctl restart go2rtc-peanut`（樓上）。兩組 unit 分別見
`deploy/go2rtc-restart.{path,service}` 及 `deploy/go2rtc-peanut-restart.{path,service}`。
因此 `catcam` 只獲得重啟這兩個指定串流服務的能力，沒有一般 root 權限。

### 中斷提示（Telegram）

`app/notify.py` 提供選用 push 通知。Preview 版本會分別監察樓上與樓下直播。
中斷持續超過 `stream_recover_after_seconds` 後，每個鏡頭只發送**一則**斷流通知；
短暫抖動不會通知。恢復時再發送附中斷時長的復原通知。例如：

```
🔴 直播中斷
🕐 時間：2026-12-21 18:30（香港時間）
📍 位置：樓上｜花生機
⏱️ 已中斷：約 75 秒

🟢 直播恢復
🕐 時間：2026-12-21 18:32（香港時間）
📍 位置：樓上｜花生機
⏱️ 中斷時間：約 120 秒
📌 直播畫面已恢復。
```

樓上及樓下均會自動修復；樓上只重啟 `go2rtc-peanut`，不會重啟樓下的 `go2rtc`。
通知採用背景任務，Telegram 不會阻塞監察 loop。發送失敗時會在 3 秒和
10 秒後重試，最多共 3 次；日誌會記下失敗類型和最終未送達狀態。
未設定憑證時則完全 no-op，
看門狗仍會靜默偵測，樓下亦會按設定自動修復。

2026-12-23 樓上直播於 17:59 中斷、17:59:46 重啟串流後恢復；18:00:08
恢復通知的 Telegram 請求失敗，舊版只嘗試一次，導致漏訊。現在串流通知會
短暫重試，並記錄錯誤類型；當次通知沒有事後補發。

Backend 啟動時會安裝敏感 URL logging filter。即使 `httpx` 或通知模組記錄完整
Telegram API request URL，當中的 bot token 亦會先被改寫成 `[REDACTED]` 才輸出到
systemd journal，避免日後查閱或匯出 journal 時洩漏憑證。這項處理只影響 log 文字，
不會改動實際 API request。

設定方法：

1. 在 Telegram 向 **@BotFather** 發送 `/newbot`，再複製 bot **token**。
2. 開啟新 bot 並向它發送任何訊息；用戶未先聯絡 bot 前，bot 無法主動傳訊。
3. 使用 Telegram Bot API 的 `getUpdates` 方法，讀取
   `result[].message.chat.id`，這就是 **chat id**。呼叫時請勿把 token 寫進公開紀錄。
4. 把兩者寫入 `.env`：`TELEGRAM_BOT_TOKEN=…`、`TELEGRAM_CHAT_ID=…`，然後重啟。

> **注意——強制使用 IPv4：** CT 114 會把 `api.telegram.org` 解析成 IPv6，
> 但 CT 沒有 IPv6 route，因此預設 client 及普通 `curl` 都會一直等到 timeout。
> `notify.py` 會把 socket 綁定至 IPv4 wildcard（`local_address="0.0.0.0"`）；
> shell 內請使用 `curl -4`。

### 訪客餵食提示（Telegram）

以下統一格式已部署正式版；Preview 沒有 Telegram 憑證，
故只可驗證訊息產生邏輯，不會向真實帳戶推送。

使用相同 Telegram 憑證後，每次**真正網站訪客餵食**的影片準備好時，亦會發送
提示。通知約在餵食 1 分鐘後送出，屆時影片連結已可使用：

```
🍚 訪客出糧
🕐 時間：2026-10-27 08:41（香港時間）
📍 位置：樓下｜Roll Roll 餵食機
🌐 訪客：203.0.113.45 · HK
📹 錄影：餵食片段連結
```

接線方式如下：`/feed` 會把訪客 IP 及國家暫存在短期
`visitor_feed_pending` marker；recorder 偵測到相符的出糧後會取出 marker，影片
完成時再由 `recorder._notify_visitor_feed` 發送提示。**只有網站 `/feed` 會設定
這個 marker**；PetKit App、機身按鈕及 Admin 餵食都沒有 marker 或 IP，因此不會
發送訪客通知。排程自動餵食另有專屬通知，詳見下一節。國家資料來自 Cloudflare
的 `cf-ipcountry` header，
只有國家級別，沒有外部 geo-IP，所以沒有城市或地區資料。影片連結以
`public_base_url` 組成；設定 `notify_visitor_feeds=false` 可關閉功能。

### 自動餵食提示（Telegram）

CatCam 自動餵食安全網成功出糧後，recorder 會照常製作餵食影片，並在影片完成時
發送 Telegram 通知。由於這次出糧由系統排程觸發，通知不會顯示 IP 或國家：

```
🤖 自動出糧
🕐 時間：2026-10-30 07:30（香港時間）
📍 位置：樓下｜Roll Roll 餵食機
📅 自動時段：07:00-07:30
🍚 出糧：10g
📹 錄影：餵食片段連結
```

通知共用 `TELEGRAM_BOT_TOKEN`、`TELEGRAM_CHAT_ID` 及 `PUBLIC_BASE_URL`；設定
`notify_auto_feeds=false` 可單獨關閉自動餵食通知，而不影響訪客餵食或直播中斷通知。
樓上通知顯示「樓上｜花生機」及「1 號糧倉，1 份」，只表示餵食機出糧，
不推斷花生實際有沒有吃到。上述兩類通知只在影片製作後發送；若無片會寫「錄影：未能製作」。

### 連續 5 小時沒有餵食提示（Telegram）

正式版的 `app/feedwatch.py` 每 60 秒**分別**讀取 Roll Roll 與花生機最新一筆
`feed_event`，各自計算及去重；Preview 不啟動監察。事件來源不受公開餵食時間
限制：網站訪客、Admin、餵罐罐、CatCam 自動餵食、PetKit App、機身按鈕及 PetKit
排程都會重設 5 小時計時。因此即使 06:00 的自動餵食發生在公開時間外，只要之後
沒有新事件，提示時間便是 11:00，而不是由 07:00 重新起計。

Telegram 只會在公開餵食時間內發送；如果 5 小時門檻在凌晨達到，會延至下一次
公開時間開始才通知。同一筆最後餵食只提醒一次，成功發送後以
`state.feed_inactivity_alert_key`（樓下）或 `state.feed_inactivity_alert_key_peanut`（樓上）
保存對應 `feed_event.id`；有新事件後才會啟動該鏡頭的下一輪。
如果 Telegram 拒絕或連線失敗，系統不會寫入去重 key，下一次檢查仍會重試。

```
⚠️ Roll Roll 連續 5 小時冇餵食紀錄
🕐 時間：2026-10-30 11:00（香港時間）
📍 位置：樓下｜Roll Roll 餵食機
🍚 最後餵食紀錄：2026-10-30 06:00
📌 請檢查糧兜、餵食機同 Roll Roll
```

設定 `feed_inactivity_alert_enabled=false` 可停用；門檻可用
`feed_inactivity_alert_hours` 調整。監察器只讀取 `feed_event`，不會自行出糧、改動
`last_fed_at`、cooldown 或自動餵食時段。

## 公告欄

主人可以向所有訪客發送自由文字公告。每段不同訊息會在頁面載入時顯示一次。
`POST /admin/announcement` 傳入 `{"text": "..."}` 即可設定；後端最多保留 500
個字元，空字串則隱藏公告。`GET /status` 會以 `announcement` 回傳目前文字，毋須
另設讀取 endpoint，因為前端本身每 15 秒查詢 `/status`。前端會把目前文字與
用戶上次關閉的內容（保存在 `localStorage`）比較，判斷是否再次顯示。因此修改
公告後，即使訪客曾關閉舊訊息，亦會再次看到新 popup。

每次保存都會分別執行兩件事，刻意不合併在同一個 table：

- `state`：key 為 `announcement`，與 `last_fed_at` 使用相同 key-value table。
  它**只保存目前值**，`set_announcement()` 會原地 upsert 這一 row；`/status`
  讀取的就是這裡。
- `announcement_log`：獨立 table，欄位為 `id, text, created_at`。每次保存都會
  無條件**新增一 row**，作為公告內容及時間的 audit trail。目前沒有 endpoint／UI
  讀取它，但日後仍可回答「上星期二公告寫過甚麼」，毋須當時預先截圖。

## 餵食動態（兩階段）

這是直播旁邊公開、唯讀的餵食動態欄。每次餵食機真實出糧，約相隔 1 分鐘產生
**兩則**聊天式訊息：偵測到出糧時顯示「🍚 餵咗 Roll Roll」；影片完成後顯示
附重播連結的「📹 錄影好咗」。

資料由獨立 `feed_event` table（`id, fed_at, clip, clip_ready_at`）提供。
`recorder.py` 使用與影片錄影**相同的 `times_dispensed` 信號**寫入資料，因此涵蓋
網站、PetKit App、機身按鈕及自動排程等*所有*真實出糧，不只網站觸發：

- 偵測時（`_poll_loop`）立即新增一 row，`clip` 為 NULL。影片尚未存在前約 1
  分鐘，「餵咗」訊息便讀取這一 row。
- 影片寫入後，`set_feed_event_clip()` 會按 `fed_at` 找到同一 row，再填入 `clip`
  及 `clip_ready_at`，產生「錄影好咗」訊息。若影片最終製作失敗，該 row 會保持
  沒有 clip，只顯示「餵咗」，忠實反映結果。

主人親手餵罐罐是刻意設計的例外。`/admin/wet-food` 不會操作 Home Assistant 或
PetKit，而是同步新增自己的 `feed_event.source="admin_wet_food"` row。前端立即
顯示專屬「🥫🐟 啱啱餵咗 Roll Roll 食罐罐」，並知道這個來源不會有影片，所以
不顯示「錄影整緊…」。它亦不會出現在 `/admin/history`；後者只以 PetKit 真實
出糧 counter 作資料來源。

`GET /activity` 會按新至舊回傳今日 rows；前端把每個事件展開成兩行，再按時間
排序。舊 rows 會與影片一同由 `_cleanup_old()` 按 `recording_retention_days`
清理。這套資料刻意與 `feed_log` **分開**：`feed_log` 支援「訪客餵食咗」統計，
只處理網站餵食且沒有影片資料；`feed_event` 支援公開餵食動態，涵蓋所有出糧及
影片。兩個 tables 各有不同用途，不應把一 row 強行兼任兩者。

## 自動餵食時段（安全網）

`app/autofeed.py` 是每 60 秒檢查一次的背景 scheduler，確保沒有訪客時 Roll Roll
亦不會捱餓。主人透過 `POST /admin/auto-feed` 設定 `HH:MM-HH:MM` 時段清單；資料
保存於 `state` 的 `auto_feed_windows` key，並由 `/status` 回傳，讓 Admin 面板
預先填入。每個時段內**如果無人餵過**，結束時便自動出一份。

時段必須在同一曆日內開始及完結，開始早於結束，結束時間最遲為 `22:59`，最多
10 段。`normalise_windows()` 會正規化為 `HH:MM-HH:MM`；任何無效值都令整個 API
請求回傳 `422 invalid_auto_feed_window`，而不是靜默丟棄，避免直接 POST 繞過前端。
`22:59` 加上 60 分鐘寬限期最遲為同日 `23:59`，因此不會把補餵判斷帶到翌日。

主人在設定時段內強制餵食或餵罐罐，會立即把該時段標記為已處理，即使時段長過
目前 cooldown 亦一樣。主人操作與 scheduler 共用同一把 lock，因此在時段邊界按掣，
不會與 scheduler race 而重複出糧。

每個時段在今日結束、且尚未處理時：

- 若 `last_fed_at` 距離時段結束少於一個公開 cooldown，便標記為已處理而不出糧。
  時段內的主人強制餵食早已透過上述即時流程標記完成。
- 否則，在結束後 `_GRACE_MINUTES`（60 分鐘）寬限期內，系統會設定
  `state.auto_feed_pending` marker、呼叫 `ha.dispense()`，並以
  `record_feed(..., "auto:system", source="auto")` 記錄。這可避免服務停機跨過
  時段後，數小時才突然補餵；超過寬限期只會標記完成，不會出糧。

`auto_feed_handled` 是保存在 `state` 的 `{window: "YYYY-MM-DD"}` map，確保重啟
不會再次觸發今日已處理時段。自動餵食**會**推進目前公開 cooldown；它在
`feed_log` 以 `auto:` 標記，因此不計入「訪客餵食咗」。PetKit 外部出糧則只更新
`last_fed_at` 與 `feed_event`，不會混入網站 `feed_log`。

`replace_windows()` 在 Admin 儲存時只保留仍存在於新 `auto_feed_windows` 清單的
handled keys，已取消時段的舊 key 會移除；同一時段目前的處理日期則保留，避免普通
儲存動作解除今日的防重複保護。毋須午夜清空，因為翌日日期不相同時 scheduler
自然會重新處理。若一個**新加入**的時段在儲存一刻已經完結，系統先把它標記為今日
已處理，並在 response 的 `starts_tomorrow` 列出，令它由明日生效而不會立即追補。

自動餵食的 `feed_event` row 由唯一寫入者 **recorder** 建立，而不是 scheduler。
recorder poller 偵測到出糧後，會呼叫 `pop_auto_feed_pending()`；marker 新鮮（少於
90 秒）時，事件便標記為 `source="auto"`，並把時段寫入 `note`。前端會顯示 🤖
「冇人喺……餵……自動餵咗」專屬訊息，仍然保留兩階段，稍後再顯示影片完成。這可
確保每次真實出糧只有一個事件，沒有重複，同時保留專屬訊息及影片。

主人強制餵食使用相同的非同步偵測路徑。`POST /admin/feed` 成功後會保存短期
`state.admin_feed_pending` marker；recorder 看到相符的 PetKit counter 增加時，
會消耗 marker 並寫入 `feed_event.source="admin"`。這樣動態及影片會連接到真實出糧，
亦不會再把主人觸發事件錯誤 fallback 成一般 `visitor`。

## 部署至 LXC（Debian 13，毋須 Docker）

```bash
# 在 CT 內以 root 執行
apt update && apt install -y python3 python3-venv python3-pip
useradd -r -m -d /opt/catcam-backend catcam || true

# 把這個資料夾複製至 /opt/catcam-backend，然後：
cd /opt/catcam-backend
python3 -m venv catvenv   # 名稱需要配合 deploy/catcam.service 的 ExecStart
catvenv/bin/pip install -r requirements.txt

cp .env.example .env
#  >>> 編輯 .env：設定 HA_TOKEN，並檢查 HA_URL／entity <<<
chown -R catcam:catcam /opt/catcam-backend

# 安裝服務
cp deploy/catcam.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now catcam
systemctl status catcam --no-pager
```

## go2rtc 設定（直播處理流程）

樓上旁邊 RTSP 鏡頭目前只用於 Preview 畫中畫。獨立的
`go2rtc-sidecam.service` 讀取 CT 114 私有 `/etc/catcam/sidecam.yaml`，只在
`127.0.0.1:1986` 提供 API，不開 RTSP／WebRTC 監聽。Repository 只保存
`deploy/go2rtc/go2rtc-sidecam.example.yaml` 模板及 service unit，**不保存 RTSP
登入資料**；私有檔案權限為 `catcam:catcam`、0600。服務關閉標準輸出／錯誤輸出，
避免 go2rtc 失敗日誌把來源 URL 寫進 journal。這條串流不啟動 buffer、餵食錄影
或 streamwatch，不改動兩部餵食機的餵食邏輯。

`deploy/go2rtc/go2rtc.yaml` 及 `deploy/go2rtc/go2rtc.service` 是 CT 114 實際
運行檔案（`/opt/go2rtc/go2rtc.yaml`、`/etc/systemd/system/go2rtc.service`）的
repository 副本。go2rtc 本身不是由這個 repo 安裝，而是獨立 binary 及 systemd
unit；但設定包含專案中最難發現的重要修正：WHEP auth-proxy workaround、iOS
Safari codec mismatch 修正、燒錄時間，以及 VAAPI 硬件編碼 `exec:` command。
每項完整歷史記錄在 `my-homelab` skill 的 CatCam 章節。

**在 CT 修改任何一個檔案後，都要把改動複製回這個資料夾並 commit；這些檔案沒有
其他版本歷史。** 請依 `catcam-ct114-transfer` skill 的同步方式部署：
`cat deploy/go2rtc/go2rtc.yaml | ssh root@upsn150-pve "pct exec 114 -- tee /opt/go2rtc/go2rtc.yaml > /dev/null" && ssh root@upsn150-pve "pct exec 114 -- systemctl restart go2rtc"`.

在 CT 內測試：

```bash
curl localhost:8080/status
curl -X POST localhost:8080/feed -H 'cf-connecting-ip: 1.2.3.4'
```

## 取得 HA token

在 Home Assistant 左下角按自己的用戶 → **Security** →
**Long-lived access tokens** → **Create**。把 token 以 `HA_TOKEN` 名稱貼入 `.env`，
並確保 `.env` 不會加入 Git。

## 對外開放服務

服務監聽 `127.0.0.1:8080`。把 SvelteKit app 放在前方，可以在同一個或另一個 CT，
再新增指向 CT 的 Cloudflare Tunnel route。知道網站網域後，
在 `.env` 把 `CORS_ORIGINS` 設成網站 origin；`*` 只應用於本機測試。

## 注意事項

- 只使用**單一 worker**，現有 systemd unit 已按此設定。防洗版 limiter 及 feed lock
  都只存在記憶體。
- 如要修改每份份量或開放時間，只需編輯 `.env` 並重啟。Cooldown 日常由秘密通道
  設定；`.env` 的 `COOLDOWN_MINUTES` 只在 DB 尚未保存 Admin 值時作 fallback。
