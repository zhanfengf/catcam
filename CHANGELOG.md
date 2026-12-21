# Changelog

版本記錄,新嘅喺上面。每項列返對應嘅 git commit hash,想睇完整 diff 用 `git show <hash>`。

純 Proxmox host/CT 層面嘅設定(例如 CT 114 嘅 `dev0` GPU passthrough、記憶體分配、`/etc/apt/sources.list.d/pve-enterprise.sources`)**唔屬於呢個 repo 嘅範圍**,呢類改動只會記喺 `my-homelab` skill 同每日工作日誌,呢度唔會列。`go2rtc.yaml`/`go2rtc.service` 本身由 `v0.8.0` 開始已經帶入 `catcam-backend/deploy/go2rtc/`,有埋正常 commit history。

## v1.2.1 — 手機主畫面圖示與雙貓分享預覽（2026-12-22）

- `468f9cb` 加入凱雯提供的兩貓插畫作為手機主畫面圖示，保留原圖，製作 iPhone 180px、Android 192px／512px／maskable 及瀏覽器 favicon；manifest 設定「家下有寶」與獨立視窗顯示。
- 網址標題、描述及 Open Graph／Twitter 分享資料改為「家下有寶直播｜Roll Roll 與花生」，預覽圖使用兩貓插畫。正式站已核對 HTML 欄位、圖檔雜湊與 Preview／正式環境身份；實際手機主畫面顯示及外部平台快取更新仍待觀察。

## v1.2.0 — 樓上畫中畫、雙鏡頭管理與冬天音樂（2026-12-22）

- `e0451f0` 樓上直播及雙鏡頭首頁加入旁邊 RTSP 鏡頭畫中畫；獨立 `go2rtc-sidecam` 只提供直播，不參與出糧或錄影。RTSP 憑證只在 CT 114 的私有設定檔，repo 只保存範例。
- `dde7b4a` 雙鏡頭首頁解鎖 Admin 後，樓上／樓下分別顯示管理區；公告與 Cooldown 保持全站共用。背景音樂改用 `City_winter.ogg` 製作的 10% 音量 MP3。
- `db30a62` 正式版已部署並驗證冬天 MP3 檔案與本機 SHA-256 一致，小鏡頭 WebSocket 升級成功；`City_summer` 原檔與 MP3 已移出專案及兩個網站的目前目錄。Cloudflare 快取到期前仍可能回傳舊網址。實際 iPhone Safari 的三串流效能，以及正式版 Admin 寫入操作仍待驗收。

## v0.21.0 — 5 小時沒有餵食 Telegram 警報（2026-10-30）

- `21c06e4` 新增 `feedwatch.py` 背景監察器，每 60 秒讀取最新 `feed_event`；如果真實時間連續 5 小時沒有任何餵食動態，便只在公開餵食時段內向主人發送 Telegram 警報。
- 公開時間外的 CatCam 自動餵食、PetKit App／機身按鈕、PetKit 排程及 Admin 餵罐罐都會重設 5 小時計時；如果門檻在凌晨達到，延至下一次公開時間才提醒。同一筆最後餵食只提醒一次，有新事件後才重新計時。
- Telegram 確認成功後才保存 `state.feed_inactivity_alert_key`；傳送失敗不會錯誤去重，下一輪會重試。監察器不出糧、不改 cooldown、`last_fed_at` 或自動餵食設定。
- 新增測試後 Backend 共 `18/18` 通過；真實 Telegram 測試回覆 `HTTP 200`／`ok=true`，測試前後四張 table 完整內容 SHA-256 相同，確認沒有改動資料。此版本發布時尚未部署至 CT 114。

## v0.20.0 — 自動餵食 Telegram 通知（2026-10-30）

- `5e44f35` CatCam 自動餵食安全網成功出糧及完成錄影後，會向主人發送 Telegram 通知，內容包括「自動餵食」、時間及可直接播放的錄影片段連結；由於並非訪客觸發，通知不會顯示 IP 或國家。
- 若影片製作失敗，通知會明確顯示「錄影片段整唔到」；可用 `NOTIFY_AUTO_FEEDS=false` 單獨關閉，不影響訪客餵食或直播中斷通知。
- 新增完整測試覆蓋自動餵食來源、影片完成後發送、通知文字及不包含 IP；功能已部署至 CT 114，服務及公開 health check 均通過。

## v0.19.2 — 餵罐罐按鈕統一使用罐頭魚 emoji（2026-10-30）

- `9870a2a` 秘密通道按鈕由 `🥫` 改為 `🥫🐟`：中文顯示「🥫🐟 餵罐罐（唔出乾糧）」；英文顯示「🥫🐟 Feed Wet Food (no kibble)」。既有 Admin 規則不變：可在時間外或 cooldown 中按，成功後重設 120 分鐘，不出乾糧、不錄影。

## v0.19.1 — 餵罐罐使用專屬動態（2026-10-29）

- `cb3f551` `admin_wet_food` 餵食動態改用專屬文字「🥫🐟 啱啱餵咗 Roll Roll 食罐罐」，英文介面同步顯示「🥫🐟 Just fed Roll Roll wet food」；一般乾糧事件維持「🍚 啱啱餵咗 Roll Roll」。

## v0.19.0 — Admin 餵罐罐（2026-10-29）

- `9529248` 秘密通道新增「🥫 餵罐罐」：`POST /admin/wet-food` 只記錄主人親手餵罐頭，完全唔 call Home Assistant、唔出乾糧、唔啟動錄影；寫入 `feed_log`（`amount=NULL`、`admin_wet_food:` 前綴）及 `feed_event.source="admin_wet_food"`。
- 罐頭係真實一餐，所以會由按下時間重設 120 分鐘公開冷卻，亦會即時完成命中嘅自動餵食時段，避免稍後再補乾糧；但唔計入「訪客餵食咗」及 PetKit 今日出糧紀錄。
- 餵食動態即時顯示「🍚 啱啱餵咗 Roll Roll」，並按來源判斷無需錄影，唔會永久卡住「錄影整緊…」。新增 Backend 測試及同步兩份 Caddy route。

## v0.18.1 — 強制餵食動態標記為 Admin（2026-10-29）

- `e69e06d` `POST /admin/feed` 成功後新增短期 `admin_feed_pending` marker；Recorder 偵測到對應 PetKit 出糧時會寫 `feed_event.source="admin"`，不再錯誤落入 `visitor` fallback。冷卻、自動餵食防重複及錄影流程不變。
- CT 114 現有、已確認由 Admin 強制餵食產生的 `feed_event ID 10`，由 `visitor` 修正為 `admin`。
- 新增測試覆蓋 marker 只消耗一次、Recorder 分類，以及 Admin endpoint 寫入 marker。

## v0.18.0 — 強制餵貓重設公開冷卻並完成自動餵食時段（2026-10-29）

- `2294920` 強制餵貓仍可繞過當刻嘅冷卻及開放時間，但成功出糧後會更新 `last_fed_at`，由該刻重新開始 120 分鐘公開冷卻；仍然用 `admin:<ip>` 排除喺「訪客餵食咗」統計之外。
- 強制餵發生喺自動餵食時段內時，會即時把所有命中時段寫入 `auto_feed_handled`，即使時段長過 120 分鐘，結束時都唔會再補餵。強制餵同排程檢查共用一把 async lock，封住時段邊界同時出糧嘅 race condition。
- 模擬訪客出糧改用 `source="admin_test"` 明確保留舊行為：真出糧、照出餵食動態及錄影，但唔更新公開冷卻、唔計訪客統計。
- 新增 3 個單元測試，覆蓋強制餵重設倒數、模擬出糧保持原倒數，以及長時段內強制餵會標記完成。

## v0.17.0 — 每次訪客餵食推送 Telegram(時間+IP+國家+片URL)(2026-10-27)

- `34d2992` Telegram alert per genuine web-visitor feed——每次**真網站訪客**餵食,片整好（~1 分鐘）後推一條去 Telegram:`🍚 有訪客餵咗 Roll Roll` + 🕐 時間 + 🌐 `IP · 國家` + 📹 片 URL。
  - 點串：`/feed` 成功時用 `visitor_feed_pending` marker 記低 `{IP, cf-ipcountry 國家, 時間}`；recorder 偵測到對應出糧就 `pop_visitor_feed_pending` 認返個 marker，片整好（`set_feed_event_clip` 之後）由 `recorder._notify_visitor_feed` 推送。
  - **只推真網站訪客**：得 `/feed` 會落 marker，PetKit app／機身掣／排程自動餵／admin 餵都冇 marker（亦冇 IP），所以唔會推。
  - 國家用 **Cloudflare `cf-ipcountry` header**（只有國家級，冇外部 geo-IP，所以冇城市/區級如「屯門」）；片連結用 `public_base_url`。`notify_visitor_feeds=false` 可關。
  - ⚠️ 私隱：IP 係個人資料，呢條推送只去 owner 自己私人 Telegram，純自己監控，唔好把 IP log 公開或入 repo。
  - 驗證：經後端真正 `_notify_visitor_feed`（含 .env + IPv4 transport）發示範、Telegram 送達；片 URL 用真實檔名測到 `http=200 video/mp4`。`cf-ipcountry` 經 Cloudflare+Caddy 到後端（同已 work 嘅 `cf-connecting-ip` 同一機制），待第一次真實訪客餵食最終確認國家顯示。

## v0.16.2 — 首次訪客語言跟瀏覽器設定自動選(2026-10-27)

- `fe2fe80` Default first-visit language from navigator.languages——之前新訪客**一律硬繁中**（`lang = localStorage || 'zh'`），冇睇地區冇睇瀏覽器語言。新增 `detectLang()` 睇 `navigator.languages`：任何 `zh*`（zh-HK/zh-TW/zh-CN…）→ 繁中,其餘 → 英文。優先次序 **localStorage 手動揀 > 瀏覽器語言 > fallback 繁中**，所以自動偵測淨係決定「第一次」睇邊種,撳過切換就永遠用返佢揀嘅。揀咗睇瀏覽器語言偏好而唔係 Geo-IP——反映訪客想睇乜語言（香港人部機設英文會見英文），而唔係佢人喺邊。純前端。

## v0.16.1 — 加 Open Graph 連結預覽(貼 link 有 Roll Roll 卡)(2026-10-27)

- `97f9cf6` Add Open Graph + Twitter card meta——之前 SPA 個 `<head>` 淨係得 charset/icon/viewport,冇 `<title>` 冇任何 `og:` tag,所以貼 `cat.kelvinp.work` 落 Telegram/WhatsApp/iMessage 只會「Loading…」然後冇預覽卡。喺 `src/app.html` 加咗靜態 og + twitter card:`<title>`、`og:title/description/url`、`og:image`(用 `static/photos/rollroll-3.jpg`,1600×1200 橫向,已去 EXIF 本身公開)、`twitter:card=summary_large_image`。貼 link 就會出 Roll Roll 大圖卡。純前端。註:Telegram 會 cache 預覽,改完要用 @WebpageBot refresh 或者貼個唔同嘅 URL 先見到新卡。

## v0.16.0 — 斷流/復原 Telegram 推送通知(2026-10-27)

- `5b022fd` Telegram push on stream outage + recovery——streamwatch 喺斷流**持續**超過 `stream_recover_after_seconds` 後 send **一條** `🔴 Roll Roll 直播斷咗(已持續約 Xs),自動修復緊…`,返到時再 send `🟢 直播復原咗(斷咗約 Xs)`。一次 outage 只響一次(`_notified_down` 去抖,唔會 flapping 狂 send),fire-and-forget 唔會阻塞 watch loop。新 `app/notify.py`,兩個 `.env`(`TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID`)留空就係完全 no-op——看門狗照偵測照自動修復,淨係唔推送。
- `ad0afa0` Force IPv4 for Telegram——CT 114 把 `api.telegram.org` 解去 IPv6,但 CT 冇 IPv6 route,預設 httpx/`curl` 會卡到 timeout。`notify.py` 用 `httpx.AsyncHTTPTransport(local_address="0.0.0.0")` 綁 IPv4 wildcard 強制行 IPv4(shell 等同 `curl -4`)。已實測:真實經後端 `notify.send` + Telegram API `ok:true` 送達凱雯個 chat。

## v0.15.1 — 斷流期間 /status 加快輪詢,復原後個掣即刻跳返(2026-10-27)

- `36a65ca` Poll /status every ~4s while offline so the button snaps back on recovery——`v0.15.0` 上線後第一次真實斷流(08:36 起 go2rtc `ERR [exec] timeout`),自動修復喺 08:39:04 準時觸發重啟 go2rtc、畫面返到,證明功能 work。但凱雯發現畫面返咗之後個餵食掣仲卡住「📷 直播中斷」一陣——因為前端主輪詢係 15 秒一次,復原瞬間個掣要等下一個 poll 先更新。修法:前端 tick(每秒)見到 `reason` 係 `stream_offline`/`ha_offline` 時,改為**每 ~4 秒** refresh 一次 `/status`,等後端一翻 `stream_online`/`ha_online`,個掣就即刻跳返餵貓/cooldown 狀態,唔會呆住。純前端。

## v0.15.0 — 斷流時自動 disable 餵食掣 + 背景自動修復(2026-10-27)

- `ec66402` Disable feeding + auto-recover on live-stream outage——補返一個大盲點:之前 `ha_offline` 淨係 ping HA `/api/` 睇 HA 本身通唔通,但最常見嗰種斷流係**PetKit 雲端 WHEP session 靜靜雞斷咗、HA 仍然報 `streaming`**,所以餵食掣照開、但畫面係黑嘅。
  - **偵測**:新 `app/streamwatch.py` 用 24/7 pre-roll buffer 嘅片段新鮮度判斷真係有冇畫面(`buffer.stream_online()`:最新片段要大過 byte floor `buffer_min_segment_bytes`=20KB **而且** mtime 喺 `stream_stale_seconds`=30s 內)。個 byte floor 係特登加——go2rtc up 但收唔到畫面嗰陣,ffmpeg 會不停重連、churn 出近乎空嘅片段仲帶住新 mtime,唔篩走就會假報「正常」。
  - **效果(凱雯要嘅)**:`GET /status` 加 `stream_online`;餵食機正常但串流斷咗嗰陣,`can_feed`/`reason` 覆寫做 `false`/`stream_offline`(排喺 `ha_offline` 之後),公開餵食掣 disable 兼顯示「📷 直播中斷,暫時餵唔到」——睇唔到隻貓就唔好餵。
  - **自動修復**:背景 loop(每 15s)喺斷流持續 `stream_recover_after_seconds`=75s 後,自動跑同 `fix-catcam-stream.sh` 一樣嘅次序——reload PetKit integration(`ha.reload_petkit()`)→ 等 → 重啟 go2rtc,之後 `stream_recover_cooldown_seconds`=300s 內唔再試,免得狂 query PetKit 雲。`stream_auto_recover=false` 可以淨做偵測唔自動修。
  - **重啟 go2rtc 唔使 sudo**:呢個 CT 冇 `sudo`。改用 systemd **path unit**(`deploy/go2rtc-restart.{path,service}`,root 跑)watch 一個 catcam 擁有嘅 trigger 檔;後端(非特權 `catcam` user)`touch` 個檔就會觸發 `systemctl restart go2rtc`。即係 catcam 淨係多咗「重啟 go2rtc」呢一粒能力,冇攞到任何其他 root 權。
  - 純後端 + 前端 + 兩個新 systemd unit;已 deploy 落 CT 114,真實停 go2rtc 測過 `reason` 翻 `stream_offline`、trigger 觸發 go2rtc 重啟都驗證過。

## v0.14.2 — 保留原生控制列,只隱藏直播嗰條閃動進度條(2026-10-27)

- `e07f655` Keep native video controls, hide only the live timeline scrubber——參考對方嘅做法:**保留原生 `<video>` 控制列**(播放/暫停、時間、靜音、全螢幕、⋮ PiP),**只隱藏嗰條 timeline 進度條**——因為 live MSE 串流冇真實時長,就係嗰條 bar 會喺 hover 時不停 reset、睇落似 reload。喺 `CatCamVideo` subclass 嘅 `oninit` 畀 video 加一個 `live-cam` class(唔再 set `controls=false`),全域 `app.css` 用 `video.live-cam::-webkit-media-controls-timeline { display:none }` 隱藏進度條(放全域而唔用 Svelte scoped,因為 scoped `:global` 喺 `::-webkit` pseudo-element 唔生效;用 class 限定只影響直播,錄影 lightbox 嘅進度條保留)。同時撤走咗中途試過嘅「關晒 controls + 自製全螢幕/PiP 掣」做法。純前端。

  > 註:呢個 v0.14.2 經過幾次迭代(先試過 `controls=false` 全關、再試自製掣),最終 settle 喺「原生控制列 − timeline」呢個同參考圖一致嘅方案;tag/release 已覆蓋為最終版。

## v0.14.1 — 餵食動態改聊天式排序(最新喺底)+ 自動捲到底(2026-10-27)

- `c0f2b93` Flip the activity feed to chat order with auto-scroll to newest——餵食動態欄由「最新喺頂」改做**聊天式(最舊喺頂、最新喺底)**,令每次「🤖/🍚 餵咗 → 📹 錄影好咗」一對訊息由上往下順住讀,同最初參考圖一致。有新提示時用 `afterUpdate` **自動捲到底**(只喺行數真係變咗先捲,唔會同捲返上去睇舊紀錄嘅用戶打交)。提示多過個欄高度就出 scrollbar、只顯示當日事件。純前端。

## v0.14.0 — 秘密通道可設定自動餵食安全網時段(2026-10-27)

- `466504a` Add owner-configurable auto-feed safety-net windows——秘密通道加咗「🤖 自動餵食時段」:每行一個 `HH:MM-HH:MM`。背景排程(`app/autofeed.py`,每 60 秒)喺每個時段完結時檢查,如果**期間冇任何人餵過**(睇 `feed_event`,連 PetKit app/機身掣都算)就自動餵一份——放低 `auto_feed_pending` marker、`ha.dispense()`、`record_feed(..., 'auto:system', source='auto')`。recorder 偵測到出糧時讀 marker,將嗰條 `feed_event` 標 `source='auto'` + `note=時段`,所以餵食動態會出一條 🤖「冇人喺 07:00-07:30 餵 Roll Roll,自動餵咗一份乾糧。下次可以餵:120 分鐘後」(一樣兩段式,後面跟「📹 錄影好咗」)。自動餵**會**啟動 120 分鐘公眾冷卻(`record_feed` 而家除咗 `admin` 以外所有 source 都推進 `last_fed_at`),但標 `auto:` 排除喺「訪客餵食咗」統計之外。`feed_event` 加 `source`/`note` 欄(帶 PRAGMA 守護嘅 migration);`auto_feed_handled`(`{時段: 日期}`)持久化,重啟唔會重複餵同一個時段;超過時段結束 60 分鐘 grace 就唔補餵(避免服務停過之後遲幾個鐘先餵)。新增 `GET /status` 嘅 `auto_feed_windows`、`POST /admin/auto-feed`,兩份 Caddyfile 都加咗 `/admin/auto-feed` route。

## v0.13.5 — ⓘ hover 變綠字 + 資訊卡/錄影卡 ✕ 套用 button-ghost(2026-10-27)

- `37ca01a` Info (ⓘ) hover turns the glyph emerald——「Roll Roll 直播」標題隔籬嗰個 ⓘ 掣,hover 時字體變綠色(`--accent-strong`),冇外框、冇底色——有別於下面幾個 ✕ 嗰個完整 `button-ghost` pattern。純前端。
- `3201f10` Apply the button-ghost hover to the info card (and recordings) close button——Roll Roll 資訊卡嘅 ✕(連同共用 `.info-modal` 樣式嘅錄影清單卡 ✕)都套用咗同公告 ✕、Instagram chip 一致嘅 `button-ghost` hover(綠色正方形框 + 綠色 ✕ + 10% 透明綠底)。純前端。

## v0.13.4 — 公告 ✕ hover 補 10% 透明綠底(Lattice button-ghost pattern)(2026-10-27)

- `d02325c` Add the 10% emerald wash to the announcement close-button hover——承接 v0.13.3,公告彈窗 ✕ 嘅 hover 補返 `rgba(6, 201, 136, 0.1)` 10% 透明綠底,令佢同 Instagram handle chip 完全一致。呢個「綠框 + 綠字/圖示 + 10% 透明綠底」嘅 hover 已經正式記入個人 Lattice design-system(`200_Reference/design-systems/lattice/DESIGN.md`)做 `button-ghost` component + `primary-wash` 色票,係該系統唯一有記錄嘅 hover pattern。純前端。

## v0.13.3 — 公告彈窗 ✕ hover 加綠色正方形外框(2026-10-27)

- `1039259` Add a green square hover frame to the announcement close button——公告彈窗嘅 ✕ 關閉掣,滑鼠移上去時外面加一個綠色正方形外框、✕ 本身都變綠(`--accent-strong`)。只針對 `.announcement-modal .modal-close`,唔影響其他 modal 共用嘅關閉掣;預設留咗一層透明 2px border,所以 hover 出框時唔會推移到個 ✕。純前端。

## v0.13.2 — 公告彈窗加大 2 倍 + 文字加大(2026-10-26)

- `4230247` Enlarge the announcement popup ~2x with bigger text——公告彈窗同秘密通道嘅密碼 modal 共用 `.modal` 樣式,所以加咗一個 `.announcement-modal` 修飾 class,淨係放大公告呢個(`max-width` 340→640px、文字 14→23px、icon 同 ✕ 都放大),唔影響密碼 modal。純前端。

## v0.13.1 — 電腦版直播佈滿畫面,刪走動態欄副標題(2026-10-26)

- `8022900` Make the live view fill the desktop viewport, drop the activity subtitle——電腦版(≥1100px)直播畫面由原本置中封頂 1550px 改做佈滿成個視窗闊度(`main` 嘅 `max-width` 由 1550px 改做 `none`),同時俾 `.stage` 加咗 `max-height: calc(100vh - 160px)`,確保闊畫面喺矮視窗都唔會 overflow(video 本身 `object-fit:cover`,係裁切而唔係變形)。手機版維持動態欄疊喺直播下面。順手刪走「餵食動態」標題下面嗰句「每次餵 Roll Roll 都會自動留低一條 60 秒錄影」副標題。純前端 CSS/markup,冇郁後端同 Caddy。

## v0.13.0 — 直播側邊「餵食動態」欄,兩段式餵咗 + 錄影好咗(2026-10-26)

- `45ca110` Add a two-phase public feeding activity feed——直播畫面右邊加咗一欄「餵食動態」(闊芒並排、窄芒疊落畫面下面),唯讀,畀所有訪客睇。每一次真實出糧出**兩條**聊天式訊息:偵測到嗰刻即出「🍚 餵咗 Roll Roll 錄影整緊…」,約一分鐘後錄影 render 好再出「📹 錄影好咗,睇返錄影 ›」(撳得,用返現有 `/clips/<file>` lightbox 播放器)。後端新開一張 `feed_event` 表(`fed_at` + `clip` + `clip_ready_at`):`recorder.py` 喺偵測到出糧嗰刻(`_poll_loop`)即刻 insert 一行(`clip` 做 NULL),錄影整好先 `set_feed_event_clip()` 補返 clip——即係同觸發錄影同一個 `times_dispensed` 信號,所以**連 PetKit app、機身掣、自動餵都影到**,唔止網站觸發嘅餵食。新加嘅 `GET /activity` 回傳今日嘅事件,前端用 `activityLines` 展開成兩行再按時間排。故意同 `feed_log`(「訪客餵食咗」統計,淨係網站餵食、冇錄影資訊)分開兩張表做兩件事,完全冇改動現有嘅餵食/統計邏輯。Caddy `@api` 清單同步加咗 `/activity` route(兩份 Caddyfile 都改,避開之前中過兩次嘅 SPA fallback 伏)。`feed_event` 由後端重啟嗰刻先開始記,之前嘅餵食唔會追溯顯示。

## v0.12.0 — 大聲公重開公告制 + 全站自訂 cursor(2026-10-26)

- `b5cfd9a` Add a megaphone re-open button and site-wide custom cursors——語言切換掣左面加咗一粒大聲公 icon(淨係喺有公告時先顯示),撳落去會強制重新彈出公告 card,唔理 `localStorage` 記住嘅關閉狀態。同時幫成個網站換咗自訂 cursor:general cursor 係實心黑色三角箭嘴(加咗白邊,確保喺鏡頭直播深色畫面都唔會隱形);可以撳嘅元素(掣、連結)就用深藍色粗線手指(Lucide `pointer`,白色圓角方塊做底,避免透明背景喺任何地方都睇唔清)。全部用一個 `--cursor-pointer` CSS variable 集中管理——Svelte scoped style 嘅 class 選擇器優先權永遠高過單純 `button` 選擇器,所以逐個元件散落嘅 `cursor: pointer;` 改用返呢個變數,一次維護、處處生效

## v0.11.0 — 公告欄 + 歷史紀錄,補齊 README 文檔(2026-10-26)

- `cd538b2` Document the announcement banner, admin_test tagging, and HA offline check——兩份 README 之前已經同 `app/main.py` 脫節——Endpoints 表完全冇列 `/admin/feed-test`、`/admin/announcement`,冇提過 `ha_online`、`feed_log` 嘅 `admin_test:` 標記、公告彈窗嘅 dismiss 邏輯。另外明文記低今次踩咗兩次嘅 Caddyfile 伏:新加任何 `/admin/*` route,CT 本機嘅 `@api path` 清單(唔淨係 repo 複本)都要同步更新,否則請求靜默跌落 SPA fallback,攞住 HTML 當 JSON 解析
- `ceea45a` Add announcement banner with an append-only history log——秘密通道可以推一句自由文字俾所有訪客(`POST /admin/announcement`),`GET /status` 帶返呢個文字,前端一入站就彈出(重用現有 `.modal` 樣式),撳 ✕ 關閉會記住**實際文字**落 `localStorage`,所以改咗公告內容會令所有人(包括之前已經撳過關閉嘅)再見到一次。`state.announcement` 淨係存現時生效緊嗰個值(同 `last_fed_at` 一樣嘅 upsert 寫法),獨立開多一張 `announcement_log` table 每次儲存都 append 一行——故意唔用同一行解決兩個唔同問題(「而家生效緊嘅係乜」vs「過去出過咩、幾時出」)

## v0.10.0 — HA 離線偵測、模擬訪客測試出糧、README 截圖(2026-10-26)

- `7784459` Add screenshot gallery to README——截咗餵貓制四種狀態(ready/cooldown/outside-hours/ha-offline)同已解鎖嘅 admin 面板,放入 `docs/screenshots/`;ha-offline 嗰張特登喺 Playwright 層面擋晒 camera 嘅 WebSocket(連 constructor 都 mock 咗)同 HLS fallback 先截,因為真實 HA 斷晒嗰陣連鏡頭都會一齊斷,唔淨係餵貓制
- `3d23b1f` Add HA offline detection and an admin-only simulated-visitor test feed——背景 task 每 15 秒獨立 ping 一次 HA,`/status` 帶多個 `ha_online` 欄位,一旦 HA 連唔到就覆蓋返 `can_feed`/`reason`,前端餵貓制會喺 ~15 秒內自動 disable、顯示「🔌 餵食機離線」,唔使等訪客撳落先見到 502。同時喺秘密通道加咗一粒「🧪 模擬訪客出糧」制(`/admin/feed-test`),出真糧測試成條 dispense pipeline,用 `admin_test:` 標記喺 `feed_log` 排除喺公開「訪客餵食咗」統計同公眾冷卻時間之外(同原有嘅 `admin:` 強制餵分開嚟)
- `654c8af` Add logging for recorder's silent live-export fallback failures——`recorder.py` 之前 buffer 空咗、或者 live export 嗰個 HTTP call 失敗,會完全靜默咁跳過,而家加返 warning log,下次有「冇生成錄影」嘅報告可以直接喺 log 查到實際卡喺邊一步

今次三個 commit 全部由一次真實嘅 PetKit/Agora WebRTC 斷流事件(2026-10-26,前後斷咗成 45 分鐘)直接驅動——斷流本身發生喺 go2rtc↔Home Assistant 呢一層,同呢個 repo 嘅程式碼完全無關,純屬上游雲端服務嘅瞬斷;但事件暴露咗兩個缺口:冇辦法喺 HA 斷咗嗰刻主動通知訪客(只能等佢撳落先見到錯誤),同埋出糧流程冇一個安全嘅測試手段(每次測試都要用返會污染公開統計嘅強制餵)。呢次改動就係填返呢兩個缺口。

## v0.9.0 — 24/7 pre-roll 緩衝,餵食片終於見到 Roll Roll 跑過去(2026-10-26)

- `42b426f` Add precise keyframe-accurate trim to the pre-roll splice, tune the window——幫 pre-roll 拼接加多一步精準裁剪(`-ss`/`-t` 喺 concat 完嘅片度再裁一次,`-c copy` 唔轉碼),將原本「成個 5 秒 segment 粗粒度」嘅精度,提升到受限於 keyframe 間距(~1.8 秒)嘅水平。同時將 `pre_roll_seconds`/`post_roll_seconds` 由最初嘅 3/57 調校到 15/45(覆蓋返實測 ~15 秒嘅觸發偵測延遲),總長維持 60 秒
- `0ada9ec` Document pre-roll vs 24/7 buffering distinction and the full splice pipeline——喺 README 補充「pre-roll 係目標、24/7 緩衝係唯一做得到嘅手段」嘅概念解釋,加埋對比表同線性時間軸圖,方便之後參考
- `1b2b391` Add 24/7 pre-roll buffer so feed clips show the cat running over——新增 `app/buffer.py`,24/7 用 `-c copy` 由 go2rtc 嘅 RTSP 攞 `petkit_h264`,切做 5 秒一段嘅 rolling buffer;`recorder.py` 出糧觸發時由 buffer 拼返「觸發前 + 觸發後」嘅畫面,唔再淨係靠觸發後先開始錄(之前嘅做法無論幾快都影唔到貓跑過去,因為根本冧咗做咗嘅畫面冇得補錄)

端對端驗證咗兩次:觸發出糧,片頭第一幀嘅燒入時間戳同「觸發時間 - pre_roll_seconds」計算出嚟嘅數值完全脗合(其中一次仲啱啱好對正咗真實撳制嗰一刻)。

## v0.8.0 — go2rtc VAAPI 硬件編碼 + 設定帶入版本控制(2026-10-26)

- `de8cec7` Bring go2rtc.yaml/service under version control, starting with the VAAPI switch——`petkit_h264` stream 由 `ffmpeg:...#video=h264` 簡寫(內部用 `libx264` 軟件編碼)改做手寫 `exec:` 命令,用 `h264_vaapi` 經 CT 114 嘅 `/dev/dri/renderD128` 做硬件編碼,CPU 由 ~40% 跌到 ~15%(單核)。同時將 `go2rtc.yaml`/`go2rtc.service` 由「只喺 CT 114 度留 `.bak`、零 git history」帶入呢個 repo(`catcam-backend/deploy/go2rtc/`),之後改動都有真正 diff 可以睇

## v0.7.0 — Gallery 互動 + LIVE 狀態反映真實連線(2026-10-25 – 2026-10-26)

- `b96a112` Clarify that feed clip recording triggers on any real dispense
- `a12223b` Tie the LIVE badge to the actual camera WS connection state
- `669c990` Add hover glow to gallery photos; fix clipping on all four sides

## v0.6.0 — 餵食錄影 + 每週精華(2026-10-25)

- `173896d` Document feed-clip recording, weekly highlights, and info-modal docs
- `1f99ba1` Add per-feed clip recording, weekly highlight reel, and info-modal polish

## v0.5.0 — Roll Roll 資料卡(2026-10-25)

- `4b4c7fa` Polish Roll Roll info modal: lightbox, layout, Lattice styling
- `29eb17a` Add Roll Roll info modal with bio, Instagram link, and photo gallery

## v0.4.0 — PetKit 餵食紀錄 + 冷卻時間分離(2026-10-25)

- `641cc36` Update docs for the times_dispensed history fix and label rename
- `9facff6` Fix feed-history lag; auto-refresh after admin feed
- `13206cb` Rename visitor-feed stat label to 訪客餵食咗
- `2dcb642` Add PetKit feed-history view to the admin channel; tighten visitor-feed stat
- `07ba756` Isolate admin feed cooldown from public, burn timestamp into stream, polish stage controls

## v0.3.0 — UI 重做,Lattice design system(2026-10-25)

- `aa9394f` Update docs to match current architecture
- `534d269` Shrink desktop video width so the hint line fits without scrolling
- `a641daa` Replace admin accent color with Design.md teal-to-orange gradient; tidy hint punctuation
- `604eebb` Polish layout: bigger video, tighter header, admin-only stat
- `01e6a8a` Redesign UI: overlay controls on video, LIVE badge, zh/en toggle
- `64206b9` Switch to Lattice light theme and brighten primary green
- `09ab6d5` Rebrand UI to Roll Roll with Lattice Dark color system

## v0.2.0 — 直播 + 秘密管理通道(2026-10-25)

- `5a9d515` Add secret admin channel and live camera streaming

## v0.1.0 — 初始架構(2026-09-07)

- `69f31e7` add README on top-level
- `71a876a` add backend and frontend
- `0367bfe` first commit
