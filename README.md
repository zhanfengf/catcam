# 🐱 CatCam

一個公開的**網上餵貓**應用程式。訪客開啟連結後，可以觀看貓咪直播並按掣出一份
乾糧；系統會執行共用 cooldown、開放時間及防洗版等規則。餵食按鈕最終經由
Home Assistant 控制真實智能餵食機。主人可連按標誌 5 次開啟隱藏 Admin 通道，
再以 HMAC 簽署請求繞過公開規則。

```
訪客瀏覽器
      │
      ├────────────────────────────────────────────┐
      ▼                                             ▼
SvelteKit 前端  ──►  FastAPI 後端  ──►  Home Assistant REST API  ──►  🍚 餵食機
  （靜態 SPA）       （規則及狀態）        (text.*_manual_feed)
      │
      ▼
go2rtc (WebSocket + MSE)  ──►  Home Assistant WHEP  ──►  📷 PetKit 相機
```

### 隔離 Preview 環境

新功能先部署到 Preview 環境驗收，不直接改動正式站。Preview 使用 port `8081`、獨立
`/opt/catcam-preview/data/catcam-preview.db`，並以 `PREVIEW_MODE=true` 運行。
它不載入 HA 或 Telegram 憑證，不啟動 recorder、buffer、streamwatch、highlights
或 feedwatch；所有訪客／Admin／自動餵食都只寫入 Preview DB。畫面頂部會固定顯示
「模擬環境」警告。直播可共用唯讀 go2rtc 畫面，但任何 Preview endpoint 都沒有
控制真實餵食機的路徑。

### 雙貓擴充（正式版已部署；實機出糧待驗）

正式版及 Preview 現可切換 Roll Roll／花生直播、餵食按鈕、餵食動態及錄影清單。花生使用
Gemini 2 的 **1 號糧倉，每次 1 份**；兩隻貓各有自己的最後餵食時間及倒數，
但共用 Admin 設定的 Cooldown 分鐘數（目前 180 分鐘）與公開時段。
花生機的出糧只記作「花生餵食機出糧」，不表示花生實際吃下該份食物。
Preview 的花生餵食只寫入隔離資料庫，不會叫真機出糧。
樓上與樓下現在各有 Admin 管理：強制出糧、模擬出糧、餵罐罐、每日罐頭餐預約、
禁食及最多 10 段自動餵食時段各自運作。某隻貓的預約、禁食、出糧及排程完成紀錄
不會改另一隻貓的狀態。**Cooldown 分鐘數及公告仍是全站共用設定**；兩隻貓的
最後餵食時間及倒數則各自獨立。樓上自動出糧使用 Gemini 2 的 1 號糧倉 1 份。
首頁同時顯示樓上（花生機）與樓下（Roll Roll 機）直播：電腦左右並排、
手機上下排列；點鏡頭可進入對應單鏡頭餵食頁，返回箭嘴可回首頁。正式版及 Preview
背景音樂均使用 `City_winter.ogg` 製作的 10% 音量 MP3；冬天原檔保存在前端
`static/music/`，舊夏天曲目已從專案及目前網站檔案移走。
`City_winter`、六角雪花與 `#DB1A1A` 紅白配色已整合為可一併啟用／結束的
[聖誕主題](docs/christmas-theme-plan.md)；2026-12-31 00:00 HKT 起回復平日配色、
停止雪花，音樂轉回 `Warm_Memory`，保留期間的功能更新。完整主題已部署正式版與 Preview。

樓上卡片及樓上放大畫面新增旁邊 RTSP 鏡頭畫中畫；雙鏡頭首頁會同時
載入樓上主鏡頭、樓下鏡頭及這個小鏡頭。它使用獨立 `go2rtc-sidecam` 服務，
只提供唯讀直播，不參與餵食、倒數或餵食錄影。RTSP 登入資料只存 CT 114 的
`/etc/catcam/sidecam.yaml`（`catcam` 擁有、0600），不納入 Git。
2026-12-22 測試時，鏡頭的 `/stream1` 在 RTSP `PLAY` 後斷線；`/stream2`
可輸出 1280×720 H.264、15 fps，故目前使用 `/stream2`。
雙鏡頭首頁解鎖 Admin 後，樓上與樓下各有獨立管理區；電腦左右並排、
手機上下排列，操作分別帶對應的 `pet_id`。公告及 Cooldown 仍屬全站設定，
放在兩個管理區下方。正式版已部署這個雙欄 Admin 畫面。

- [x] 第二部餵食機預定放在房內，供花生上班期間獨立使用；夜間 Roll Roll 與花生都在房內，但 Roll Roll 不需要夜間自動出糧。
- [x] 花生的餵食機須接入 CatCam，提供獨立直播、錄影、訪客出糧按鈕及餵食動態；現有房外機繼續供 Roll Roll 使用。
- [x] **選定 PETKIT YumShare Gemini 2 為房內機的 CatCam 擴充目標型號**，原因是共用碗較闊，可能讓兩隻貓同時進食。它的雙糧桶並非兩個獨立碗；無論實際是哪隻貓吃到，房內機出糧在 CatCam **只歸類為花生餵食機出糧**，不據此宣稱花生實際吃下多少，也不記作 Roll Roll 房外機出糧。
- [x] Admin 可為**兩部機**的每筆餵食事件逐隻勾選進食貓：預設歸原本的貓，也可標記另一隻或多隻貓。出糧機、原本事件及影片保留；更正只改進食歸屬，記下修改時間及前後值，可還原預設，不重新出糧，亦不改任一隻貓的 Cooldown 或 5 小時冇餵食提醒。此功能已部署正式版。
  過去已被 7 日清理刪除的事件無法在這個編輯器找回；新版本會保留餵食事件資料，只按原期限清除影片。
- [x] 已把 `source`／`other`／`both` 進食標記遷移至明確的 `feed_event_eater` 關聯表，避免「另一隻」出現歧義；資料與 API 細節見 [Backend README](catcam-backend/README.md#明確記錄進食貓)。
  2026-12-24 先以 SQLite 線上備份正式與 Preview DB 至 Proxmox `/mnt/mergerfs/catcam-backups/`，兩份完整性檢查均為 `ok`。Preview 遷移 58 筆事件／58 筆進食關聯，簽署 Admin API 實測更正與還原；正式版遷移 54 筆事件／54 筆進食關聯。舊事件 236 保持「花生機出糧、Roll Roll 進食」；今日直播顯示花生與 Roll Roll 各 2 次。未觸發真機出糧。
- [ ] Preview 的模擬餵食與新機畫面已驗證，正式版已部署；仍須做受控實機出糧驗收，尤其確認 1 號糧倉出糧後計數增加、事件與錄影歸花生。現有社群整合已有雙糧桶出糧及鏡頭路徑；[整合 Issue #243](https://github.com/Jezza34000/homeassistant_petkit/issues/243) 的後續診斷認為部分直播黑畫面／斷流與受限 NAT／UDP 網絡及 go2rtc 上游 WebRTC 未使用 Agora 動態 TURN 有關，不代表新機硬件有故障。
- [x] 2026-12-21：新機已在 PETKIT App 配對至舊機同一帳戶；區網 IP `192.168.99.224` 可連通，MAC `fc:37:6d:05:7f:fe`。Home Assistant 的 PETKIT 整合為 1.27.0；重新載入後，裝置登錄及實體仍只見舊機。尚未驗證新機出糧、直播或錄影，亦未接入 CatCam。
- [x] 2026-12-21：Home Assistant VM 111 已建立快照 `pre-petkit-130-20261221-202008`，PETKIT 整合由 1.27.0 更新至 1.30.0 並重啟 Home Assistant；舊機實體已恢復。以整合所用帳戶唯讀查詢 PETKIT 雲端，帳戶裝置清單仍只回傳舊機 `100033318`（`d4h`），沒有 Gemini 2。整合設定的 `AE` 與 `HK` 屬同一亞洲伺服器；須先核對 App 的新機帳戶／家庭歸屬，才可繼續實機驗證。未曾觸發新機出糧。
- [x] 2026-12-21 稍後：新機已出現在同一個 Home Assistant PETKIT 服務內，顯示為「小櫻管家／Yumshare Dual-Hopper With Camera」；API 核對 `sensor.yumshare_dual_hopper_2_device_status=online_ac`、`camera.yumshare_dual_hopper_2=streaming`，另有 1 號及 2 號糧倉各自的 `text.yumshare_dual_hopper_2_manual_feed_hopper_1`／`_2`。先前雲端查詢只見舊機是當時觀察，不再是目前狀態；尚未實測新機直播畫面或實際出糧，CatCam 亦未接入新機。
- [x] 2026-12-21：Preview 已接入新機唯讀直播；獨立 go2rtc 可讀出 1728×1080 H.264 畫面。模擬 `POST /pets/peanut/feed` 回傳 200，新增花生 `feed_log`／`feed_event` 並開始倒數，Roll Roll 的 `last_fed_at` 前後相同。Home Assistant 唯讀核對花生 `times_dispensed=0`、1 號糧倉手動出糧實體及相機均存在；未對真機送出出糧指令。
- [x] 2026-12-21 23:02 HKT：正式部署前建立 CT 114 快照 `pre-dualcam-prod-20261221-2302`，另以 SQLite 線上備份 `catcam.db.pre-dualcam-prod-20261221-2302`，完整性檢查為 `ok`。其後部署雙鏡頭前後端及 Caddy；正式版／Preview 身份分別為 `preview_mode=false`／`true`，兩部正式直播畫面已在瀏覽器驗證。部署前後 `feed_log=242`、`feed_event=31`、`wet_food_reservation=3`、`announcement_log=11`；未觸發實機出糧。花生在正式版尚無餵食事件，首次啟動的 5 小時提醒於 23:05 獲 Telegram API 接受，**只表示 CatCam 沒有紀錄，不能推斷花生沒有進食**。
- [x] 2026-12-22：Preview 樓上新增旁邊鏡頭畫中畫；桌面及 390px 手機寬度檢查雙鏡頭首頁與樓上單鏡頭畫面，三條直播都成功顯示影像，小鏡頭沒有遮住餵貓掣。小鏡頭在線時不加文字，停用服務時只顯示「離線」；兩部主鏡頭仍有影像，服務恢復後小鏡頭重新顯示。
- [ ] 驗收正式版在實際 iPhone Safari 的三串流播放及效能。
- [x] 2026-12-22：Preview 雙鏡頭 Admin 改為樓上／樓下兩欄，手機版上下排列；兩欄各載入自己的預約、排程、PetKit 紀錄及進食事件。瀏覽器確認樓上自動時段 0 段、樓下 1 段，兩邊 Admin 唯讀請求均回傳 200；全站公告與 Cooldown 另列一區。未觸發出糧或儲存設定。
- [x] 2026-12-22：Preview 背景音樂改用 `City_winter.ogg` 轉成的 10% 音量 MP3，保留原始 OGG；實測長度 113.976 秒、平均音量比原檔低 20 dB，網站讀取檔案的 SHA-256 與本機一致。
- [x] 2026-12-22：正式版部署樓上畫中畫、雙欄 Admin 及冬天背景音樂；部署前備份前端及 Caddy。正式站 `/status` 回傳 `preview_mode=false`，冬天 MP3 與本機 SHA-256 一致；舊夏天曲目已從專案及目前網站目錄移走，仍可從部署備份還原。Cloudflare 對舊檔案的既有快取可能在到期前繼續提供舊網址。
- [ ] 驗收正式版雙鏡頭 Admin 的兩邊管理區、全站設定及實際手機排版；Preview 已通過電腦與模擬手機的唯讀檢查。
- [x] 2026-12-22：手機主畫面圖示改用凱雯提供的兩隻貓插畫，原圖保存在前端 `assets/`；iPhone 用 180px 圖示，Android manifest 用 192px／512px 及 maskable 圖示。Preview 與正式版均已部署；正式站圖示下載檔案的 SHA-256 與本機一致，manifest 回傳 `application/json`，`/status` 回傳 `preview_mode=false`。正式版前端部署前已備份。
- [x] 2026-12-22：網址分享 metadata 改為「家下有寶直播｜Roll Roll 與花生」，預覽圖改用兩貓插畫（1200×630）。正式站 HTML 已核對 `<title>`、description、Open Graph 及 Twitter 欄位；分享圖下載檔案的 SHA-256 與本機一致。Telegram、WhatsApp 等服務的既有連結預覽可能因各自快取稍後才更新。
- [x] 2026-12-22：修正雙鏡頭節食提示：樓上或樓下獨立開啟節食時，該鏡頭在首頁與放大畫面顯示紅色「節食事態」圖。Preview 實測樓上節食時首頁及放大圖成功載入、樓上訪客掣停用、樓下節食保持關閉；測試後已把 Preview 樓上節食還原為關閉。正式版已部署並先備份原前端，公開網址的入口檔案 SHA-256 與本機建置一致；部署前後兩部機的節食狀態均為關閉。
- [x] 2026-12-22：修正「餵食錄影」視窗只讀樓下的問題。正式版使用獨立建置的 `30a6cd7` 部署，並備份原前端至 `/opt/catcam-frontend/build.pre-recordings-20261222-1328`；瀏覽器實測清單有樓上 4 條、樓下 23 條，按時間合併，沒有雪花效果。Preview 另以模擬回應驗證排序、標籤及 390px 手機寬度沒有橫向溢出。
- [x] 2026-12-22：Preview 先加入輕微六角雪花飄落效果，覆蓋雙鏡頭與單鏡頭頁面；桌面 24 朵、390px 手機 12 朵，雪層不攔截點擊，開啟「減少動態效果」時隱藏。Preview 實測 390px 頁面沒有橫向溢出；其後連同紅白配色部署正式版。
- [x] 2026-12-22：正式版部署完整聖誕主題前，備份前端至 `/opt/catcam-frontend/build.pre-christmas-v130-20261222`。瀏覽器實測主紅 `#DB1A1A`、啡紅文字 `#6B2B25`、`City_winter` 音樂、24 朵雪花；390px 手機版顯示 12 朵雪花、兩個餵貓掣、沒有橫向溢出。正式站 `/status` 為 `preview_mode=false`；部署檔案 SHA-256 與本機建置一致，節後 `Warm_Memory` 音樂檔回傳 HTTP 200。未觸發出糧或更改資料庫。
- [ ] 設計兩部機各自的訪客規則、Cooldown、餵食紀錄與錄影來源；處理朝早房門未開時 Roll Roll 暫時去不到房外機的情況，避免網站記錄了出糧但貓未能即時吃到。

## 製作原因

我想以家中的相機及智能餵食機，製作一個小型但完整、真正連接硬件的全端專案，
並安全地開放到互聯網。這個專案亦讓我實際練習 API 設計、並行處理、速率限制，
以及只在伺服器端保存秘密資料、不把金鑰放進瀏覽器等做法。

## 專案結構

| 資料夾 | 用途 |
| ------------------ | ----------------------------------------------------------------- |
| [`catcam-backend`](./catcam-backend) | Python + FastAPI 服務。執行餵食規則、呼叫 Home Assistant，並把 HA token 留在伺服器端。 |
| [`catcam-frontend`](./catcam-frontend) | SvelteKit 靜態 SPA（繁中／英文切換）。提供 go2rtc WebSocket + MSE 直播、狀態、餵食按鈕及隱藏 Admin 通道。 |

兩個資料夾各有自己的 README，詳細說明安裝及部署方法。

## 餵食規則

- **憑連結使用**：毋須登入。
- **每隻貓各自倒數**：Admin 設定一個 120–240 分鐘值，兩隻貓沿用同一分鐘數，但各自記錄最後出糧時間；同一隻貓的所有訪客共用該貓倒數。
- **開放時間**：香港時間 07:00–23:59。
- **固定份量**：每次出一份標準份量。
- **每個 IP 防洗版**：阻止單一用戶短時間內重複呼叫 endpoint，與餵食配額分開計算。
- `last_fed_at` 與 Admin 選擇的 `cooldown_minutes` 會保存至 **SQLite**，重啟服務後
  仍會保留限制。

### API 對照與 `/feed` 後端防線

| 功能 | API | 主要規則 |
| --- | --- | --- |
| 訪客餵食 | `POST /feed` | 受開放時間及目前 cooldown 限制 |
| 訪客餵花生 | `POST /pets/peanut/feed` | 同樣受公開時段及花生獨立倒數限制；只用 Gemini 2 的 1 號糧倉 |
| 管理進食標記 | `GET /admin/feed-events`、`POST /admin/feed-event-eaters` | Admin 簽署；瀏覽兩部機的舊事件並更正誰實際進食，不改出糧來源或 Cooldown |
| Admin 強制餵食 | `POST /admin/feed` | 繞過限制；成功後重設目前 cooldown |
| Admin 模擬出糧 | `POST /admin/feed-test` | 繞過限制；不改 cooldown |
| Admin 餵罐罐 | `POST /admin/wet-food` | 繞過限制；重設目前 cooldown，但不出糧、不錄影 |
| 預留罐頭餐 | `GET/POST /admin/wet-food-reservation`、`POST /admin/wet-food-reservation/cancel` | Admin 簽署；指定香港日期，一日最多一段 |
| 設定 Cooldown | `POST /admin/cooldown` | Admin 簽署；設定 120–240 分鐘並立即重新計算倒數 |
| 設定公告 | `POST /admin/announcement` | Admin 簽署 |
| 開啟禁食 | `POST /admin/fasting` | Admin 簽署 |
| 解除禁食 | `POST /admin/fasting/clear` | Admin 簽署 |
| 設定自動餵食 | `POST /admin/auto-feed` | Admin 簽署；同日時段，結束最遲 22:59 |
| 今日 PetKit 紀錄 | `GET /admin/history` | Admin 簽署 |
| 全站目前在線 | `GET /admin/online` | Admin 簽署；最近 45 秒活躍瀏覽器數，雙鏡頭與獨立鏡頭共用 |

Admin 在線數以訪客現有的 `/status` 請求估算；同一瀏覽器多分頁只計一次，
網頁停止活動約 45 秒後會從數字移除。只暫存在後端記憶體，不寫入資料庫；
服務重啟後待活躍瀏覽器下次讀取狀態再重新計數。這是瀏覽器數，不能精確代表人數。

直接呼叫公開的 `POST /feed` 亦不能繞過開放時間或 cooldown，因為後端會在
呼叫 Home Assistant 前重新檢查：

```text
任何人直接 POST /feed
          │
          ▼
每個 IP：60 秒最多 5 次
          │
          ▼
取得資料庫 last_fed_at
          │
          ▼
按香港時間重新檢查
   ┌──────┴────────┐
時間外             cooldown 中
HTTP 403            HTTP 429
不出糧              不出糧
          │
          ▼
兩項都通過才呼叫 Home Assistant 出糧
```

Admin 在公開餵食時間外記錄餵罐罐後，系統會同時考慮「目前 cooldown 結束」及
「公開餵食時段開放」；公開按鈕以兩者中較遲的時間作為倒數終點。以下以 120 分鐘
設定為例：

| 餵罐罐時間 | 120 分鐘後 | 公開餵食最早時間 | 按鈕大約顯示 |
| --- | --- | --- | --- |
| 凌晨 01:00 | 03:00 | 07:00 | `🍚 餵貓 6 小時 0 分鐘` |
| 凌晨 05:30 | 07:30 | 07:30 | `🍚 餵貓 2 小時 0 分鐘` |
| 早上 06:30 | 08:30 | 08:30 | `🍚 餵貓 2 小時 0 分鐘` |

## 畫面截圖

餵食按鈕每次只會顯示一種狀態。`GET /status` 會回傳 `can_feed` 及 `reason`，
前端再按結果顯示對應畫面：

| 狀態 | `reason` | 訪客看到的畫面 |
| ----- | -------- | ---------------------- |
| 可以餵食 | `ok` | <img src="docs/screenshots/feed-ready.png" width="220" alt="餵食按鈕可以使用"> |
| Cooldown 倒數中 | `cooldown` | <img src="docs/screenshots/feed-cooldown.png" width="220" alt="餵食按鈕顯示 cooldown 倒數"> |
| 不在開放時間 | `outside_hours` | <img src="docs/screenshots/feed-outside-hours.png" width="220" alt="餵食按鈕顯示距離開放時間的倒數"> |
| 餵食機／Home Assistant 無法連線 | `ha_offline` | <img src="docs/screenshots/feed-ha-offline.png" width="220" alt="餵食機離線，按鈕停用"> |
| 直播中斷 | `stream_offline` | <img src="docs/screenshots/feed-stream-offline.png" width="220" alt="直播中斷，按鈕停用"> |
| Admin 開啟禁食模式 | `fasting` | <img src="docs/screenshots/feed-fasting.jpg" width="220" alt="Admin 開啟禁食模式，直播畫面顯示節食事態遮罩並停用餵食按鈕"> |

禁食模式是最高優先狀態；即使同時出現 `ha_offline`／`stream_offline`，仍會顯示
禁食畫面，因為它是主人主動設定，而非系統故障。

後端會在背景定期查詢 Home Assistant，獨立判斷 `ha_offline`，不需要等訪客先嘗試
餵食。HA 斷線後約 15 秒，按鈕便會自動停用，而不是等用戶按下才收到 502。

除 `stream_offline` 外，上述截圖都會顯示直播畫面。截圖時使用
[`docs/screenshots/camera-live-reference.png`](docs/screenshots/camera-live-reference.png)
作為固定的「在線」參考畫面，日後重新擷取截圖時會重用同一場景，不會把當刻相機
拍到的內容放進文件。`stream_offline` 本身沒有畫面，因此該截圖會顯示中斷中的
餵食機。

雙鏡頭頁面下方有**今日餵食動態（樓上＋樓下）**，合併兩部機當日紀錄並依時間排列；
每條訊息標示樓層，錄影完成後可直接重播。樓上／樓下單鏡頭頁面仍各自顯示該機
的紀錄。前端每 30 秒更新一次，雙鏡頭餵食成功後亦會立即重新讀取兩邊紀錄。
合併動態已於 2026-12-22 部署正式版；當日實測樓上 6 條、樓下 4 條，手機 390px
畫面無橫向溢出。聖誕主題維持啟用，依原定時間自動結束。

雙鏡頭畫面在右上角「直播中」下方、單鏡頭直播影像在右上角控制掣下方，
分別顯示該機今日餵食次數，以該貓的 `feed_event` 筆數
計算，涵蓋訪客、Admin、自動餵食、餵罐罐及 PetKit 偵測；錄影完成只更新同一筆
事件，不會再加一次。讀取失敗時顯示「—」，避免誤顯為 0。
次數顯示已於 2026-12-22 部署 Preview 及正式版。正式版部署前備份前端至
`/opt/catcam-frontend/build.pre-feedcount-20261222-1901`；正式站實測樓上 5 次、
樓下 4 次，與各自 `/activity` 事件筆數一致，390px 手機畫面沒有橫向溢出。
其後把獨立鏡頭的次數由頁首移入直播影像右上角；再次備份正式前端至
`/opt/catcam-frontend/build.pre-stagecount-20261222-1907`，在正式站核對樓上 5 次、
樓下 4 次均顯示於各自直播影像內，頁首不再重複顯示。Preview 的 320px 畫面
驗證沒有遮住樓上畫中畫或重新整理掣。

2026-12-22：修正雙鏡頭頁首在手機版把音樂、公告及語言掣排到標題下一行的問題。
標題與三組控制掣現在同排；Preview 以實際 `(dev)` 標題和公告驗證，375px 手機
寬度沒有橫向溢出。320px 時 `(dev)` 標題可折行，控制掣仍在同一排。其後把同一份
前端建置部署正式版：正式站 `/status` 回傳 `preview_mode=false`，375px 畫面
實測標題、音樂、公告及語言同排，沒有橫向溢出。原 Preview 前端保留在
`/opt/catcam-preview/frontend/build.before-header-20261222-233307`，原正式版保留在
`/opt/catcam-frontend/build.before-header-20261222-233534`，可供還原。

直播旁邊（手機版在直播下方）是唯讀的**餵食動態**。每次真實出糧，不論來自
網站、PetKit App、機身按鈕或自動餵食，都會相隔約 1 分鐘顯示兩則訊息：系統
偵測到出糧時先顯示「🍚 餵咗 Roll Roll」；60 秒影片完成後，再顯示附有重播
連結的「📹 錄影好咗」。

網站訪客及 CatCam 自動餵食的影片完成後，系統亦會向主人發送 Telegram 通知。
訪客通知包含 IP 及國家；自動餵食並非由訪客觸發，所以只會標明「自動餵食」、
時間及錄影片段連結，不會顯示 IP。

正式版會分別監察兩部機最新一筆餵食動態：如果某部機連續 5 小時沒有任何
`feed_event`，便在公開
餵食時段內向主人發送一次 Telegram 警報。5 小時按真實最後餵食時間計算，因此
公開時間外的自動餵食、PetKit App／機身按鈕出糧及餵罐罐同樣會重新計時；但凌晨
不會發通知。同一段沒有餵食的時期只提醒一次，直至有新餵食事件才開始下一輪。
首次啟用一部尚無 CatCam 餵食事件的機器時，系統會從當日公開時段開始計算；提示只代表資料庫沒有餵食紀錄。

Admin 記錄餵罐罐後，動態會立即顯示「🥫🐟 啱啱餵咗 Roll Roll 食罐罐」，
重新開始公開 cooldown，並完成當刻命中的自動餵食時段。由於沒有經 PetKit
出糧，因此不會產生錄影或「錄影整緊」訊息。

### 各種餵食來源的資料紀錄

| 餵食方式 | `feed_log` | `feed_event` |
| --- | --- | --- |
| 網站訪客餵食 | ✅ | ✅ |
| Admin 強制餵食 | ✅ | ✅ |
| Admin 模擬出糧 | ✅ | ✅ |
| CatCam 自動餵食 | ✅ | ✅ |
| Admin 餵罐罐 | ✅ | ✅，但沒有錄影 |
| PetKit App 出糧 | ❌ | ✅ |
| 餵食機機身按鈕 | ❌ | ✅ |
| PetKit 自己的排程 | ❌ | ✅ |

PetKit App、機身按鈕及 PetKit 排程由裝置 counter 偵測，仍然不會新增 `feed_log`，
但會更新 `last_fed_at`、重設目前公開 cooldown，並透過 `feed_event` 重設 5 小時提醒。
Admin 模擬出糧會用一次性 marker 保持唯一例外：照常出糧、錄影及新增動態，但不改
公開 cooldown。

<img src="docs/screenshots/feeding-activity.png" width="300" alt="餵食動態：每次出糧先顯示餵咗，再顯示附重播連結的錄影好咗">

連按標誌 5 次並輸入密碼，即可開啟隱藏 Admin 通道。管理功能包括：繞過當刻
限制、但成功後重新開始公開 cooldown 的強制餵食；不影響公開 cooldown 或統計的
模擬訪客測試；只記錄主人親手餵罐頭、不出乾糧的餵罐罐按鈕；120–240 分鐘三位數
cooldown 選擇器；公告欄；自動餵食
安全網時段（時段內無人餵食便在結束時補一份）；以及今日 PetKit 出糧紀錄：

<img src="docs/screenshots/admin-panel.png" width="260" alt="Admin 面板：強制餵食、模擬測試、公告、自動餵食時段及今日 PetKit 出糧紀錄">

在自動餵食安全網時段內強制餵食，會立即把整個時段標記為已處理，避免時段結束時
再次出糧。即使該時段長過目前 cooldown，這項保護仍然有效。

Admin 面板以手機原生時間選擇器設定每段開始及結束時間，最多 10 段。開始必須早於
結束，時段不可跨午夜，結束時間最遲為 `22:59`，令 60 分鐘補餵期限最遲在同日
`23:59` 完結。Frontend 會即時提示，Backend 亦會再次驗證；直接向 API 提交無效
時段會收到 `422 invalid_auto_feed_window`，不能繞過畫面限制。

每次 Admin 儲存設定，系統會保留仍然存在的 `auto_feed_handled` key，並移除已取消
時段的舊 key，不需要在午夜清空整個 Object。日期不同本身已代表新一天尚未處理。
如果新增時段在今日已經完結，該時段會標記為今日已處理並由明日才正式生效，避免
儲存後立即追補出糧；仍在進行或尚未開始的新時段則可在今日正常生效。

### 一次性預留罐頭餐（已於 Preview 驗證）

Admin 可選指定香港日期及 15–120 分鐘的同日預留時段；每個日期最多一段，可編輯或取消。開始前會按目前 cooldown（120–240 分鐘）進入餐前禁乾糧期。建立時若最近一次餵食令餐前時間不足，API 會拒絕並提示最早可開始時間。禁糧期及預留時段內，公開 `/feed` 會顯示等候倒數；相撞的 CatCam 自動餵食只跳過當日一次，原因記入 `auto_feed_skip_log`。

預留期間的按鈕在餐前倒數至**罐頭餐開始**；進入預留時段後改為顯示距離**時段結束**的時間。這個畫面倒數與 `next_feed_at` 不同：`next_feed_at` 仍是訪客最早可再次出乾糧的時間。

Admin 按「餵罐罐」可提早完成預約，cooldown 仍由實際餵食時間開始。時段結束仍未記錄餵罐，公開規則恢復且 Telegram 提醒；5 小時無餵食提醒照常發送，並註明正等候罐頭餐。Admin 強制或模擬出糧會取消預約；偵測到 PetKit App／機身／自身排程出糧亦會取消並以 Telegram 通知。若 Admin 加長 cooldown 令現有預約不再滿足餐前空肚時間，儲存 cooldown 後會取消預約。

預約保存在新增的 `wet_food_reservation` 表；預留本身不寫入 `feed_log`、`feed_event`，實際按「餵罐罐」才按原有規則記錄。Preview 使用獨立資料庫及模擬出糧，不連接 Home Assistant 或 Telegram。

#### 預留罐頭餐的 Telegram 訊息

以下訊息範本已部署正式版；日期與時間會換成該筆預約的實際值。Preview 沒有 Telegram 憑證，不會發送。

| 觸發條件 | 訊息內容 |
| --- | --- |
| 預留時段結束，仍未按「餵罐罐」 | `🥫 罐頭餐預約已結束`；時間、樓層／餵食機、原訂時段各佔一行；最後註明「未記錄餵罐；公開餵食已恢復原有規則」。 |
| 餐前禁糧期／預留時段內偵測到 PetKit App、機身按鈕或 PetKit 排程出糧 | `⚠️ 罐頭餐預約已取消`；時間、樓層／餵食機、原訂時段各佔一行；註明 PetKit 出糧令餐前禁乾糧時間無法保證。 |
| 連續 5 小時沒有餵食動態，且當時正等候罐頭餐 | 原有 5 小時提醒內容照發，最後加一行 `🥫 RollRoll等下食罐罐` |

儲存／修改預約、Admin 手動取消、Admin 強制或模擬出糧取消預約、按「餵罐罐」完成預約，以及自動餵食因預約跳過，**不會額外發一則預約 Telegram**。系統每約 60 秒檢查逾時預約；Telegram 發送失敗會保留待發狀態，下次檢查重試。
所有現有餵食 Telegram 訊息統一按「事件 → 香港時間 → 位置／餵食機 → 原因或訪客資料 → 錄影（如有）」排列。Admin 強制／模擬出糧及親手餵罐罐仍不新增即時通知。
直播看門狗亦採用同一格式：樓上、樓下各自於持續斷流達門檻後提醒一次，恢復時再通知中斷時長。兩部鏡頭各自自動修復及重啟對應的 go2rtc；Preview 不啟動看門狗。

#### 鏡頭變更時的 Telegram 檢查

2026-12-21 核對 CT 114：正式版已設定 bot token、chat ID，Telegram `getMe`、`getChat` 均回 `200 / ok=true`。雙鏡頭正式部署後，花生首次 5 小時提醒的 `sendMessage` 回 `200`，其餘類別尚未逐項實際送達驗收。Preview 的 systemd 明確清空 Telegram 憑證及關閉各通知。

| 事件 | 正式版目前 | Preview 程式 |
| --- | --- | --- |
| 訪客出糧 | 樓上、樓下已設定；影片完成後才發 | 兩部機各自標記來源及錄影片段；不外送 |
| CatCam 自動出糧 | 樓上、樓下已設定；影片完成後才發 | 兩部機各自標記時段及錄影片段；不外送 |
| 直播中斷／復原 | 樓上、樓下各自監察、通知及自動修復 | 兩部機各自判斷、重啟對應串流；Preview 不啟動看門狗 |
| 連續 5 小時冇餵食紀錄 | 樓上、樓下各自計時及去重；花生首次提醒已由 Telegram 接受 | 兩部機各自計時及去重；Preview 不啟動監察 |
| 罐頭餐預約 | 樓上、樓下逾時／PetKit 出糧取消會提醒 | 兩部機各自處理；Preview 不外送 |

每次**新增、移除或重新對應鏡頭／餵食機**，逐項核對上表的事件來源、貓／樓層標籤、開關、Telegram 憑證是否存在、正式版與 Preview 實際部署版本，以及該鏡頭的出糧紀錄和錄影路徑。預約的「儲存／修改／手動取消」及 Admin 強制、模擬、餵罐本來就不發即時 Telegram；若要改變推送範圍，須另行決定。

### 自動餵食的 60 分鐘補餵期限

自動餵食時段是「安全網」，系統會在時段**結束後**判斷近期有沒有餵食。例如設定
`05:30-06:00`，正常情況下會在約 `06:00` 檢查：如果目前 cooldown 內已經餵過，
便只把時段標記為已處理；如果沒有，才會透過 Home Assistant 自動出糧。

如果 Backend 在時段結束一刻暫時停止，恢復後仍有 60 分鐘補餵期限：

| Backend 恢復時間 | 系統行為 |
| --- | --- |
| `06:20`（結束後 20 分鐘） | 仍在補餵期限內；重新檢查近期餵食，沒有才補出一份 |
| `07:01`（結束超過 60 分鐘） | 不再補回早上的一餐，只把該時段標記為今日已處理 |

這項限制可避免服務在很晚才恢復時，突然補執行多個小時前的餵食安排。若禁食模式
仍然開啟，監察器會直接跳過檢查而不標記時段；在 60 分鐘期限內解除禁食，下一輪
仍可重新判斷是否需要補餵。

`auto_feed_handled` 的「已處理」只代表系統已經對該時段作出決定，**不一定代表真的
有出糧**：

```text
時段結束
  ├─ 近期已餵食 ─────────→ 不出糧，標記已處理
  ├─ 沒有餵食且仍在期限內 → 自動出糧，標記已處理
  └─ 已超過 60 分鐘期限 ──→ 不補餵，標記已處理
```

因此要確認是否真的出糧，應查看 `feed_log` 及 `feed_event`，不能只看
`auto_feed_handled`。例如 `{"05:30-06:00": "2026-10-30"}` 的意思只是該時段在
10 月 30 日已完成判斷，系統今日不會再次處理同一時段。

同一 Admin 面板內的**禁食模式**是實際功能，不只是改變介面。開啟後亦會**暫停
自動餵食安全網時段**。這些時段由 `autofeed.py` 的 loop 直接呼叫 Home Assistant，
不需要公開請求；如果沒有這項檢查，系統仍可能在背景出糧。`_check_once()` 一開始
便會提早 `return`，而且不會把該輪時段標記為已處理。若在寬限時間內解除禁食，
下一輪檢查仍可正常補餵，不會無聲地跳過整天。

禁食模式**不會**改動共用 cooldown；`last_fed_at` 與 `fasting` 是兩組獨立狀態。
在 cooldown 中途開啟禁食不會重設或延長倒數；解除禁食時，如果原本 cooldown 尚未
完結，亦不會立即開放餵食。當 `fasting` 回復為 `false` 後，`/status` 只會顯示
原有 cooldown 計算結果：禁食期間已倒數完便是 `ok`，否則仍是 `cooldown` 並顯示
實際剩餘時間。

## 流程圖圖示參考

以下兩張參考圖片保留作日後研究，用於繪製 CatCam 架構、事件、資料庫呼叫及完整
程式流程：

- [`docs/references/workflow-common-symbols.png`](docs/references/workflow-common-symbols.png)：常用 workflow 圖示，包括開始／結束、處理步驟、判斷及箭嘴。
- [`docs/references/workflow-swimlane-example.png`](docs/references/workflow-swimlane-example.png)：Swimlane 範例，展示一個流程如何跨越不同角色或系統。

它們只屬參考資料，並非目前 CatCam 實作的流程圖。

## 相機串流及必須經過雲端的原因

這裡使用的 **PetKit YumShare Solo** 是內置相機的智能餵食機，不是一般 IP 相機。
它**沒有原生 RTSP 或 ONVIF 輸出**，因此不存在可像普通 IP Cam 一樣直接拉取的
`rtsp://…` URL。PetKit 透過自家雲端協定傳送影片；目前進入 Home Assistant 的
唯一支援方式，是使用雲端 WHEP session。

這段經 PetKit／Agora、Home Assistant 及 go2rtc 的串流路徑是最脆弱的一環。
斷流曾與 Agora 會話錯誤同時出現，但現有證據**不能證明**免費方案（沒有訂閱
Care+）會定期中斷相機 session，也不能把 PetKit 雲端定為唯一根因。
自動修復流程記錄在 `my-homelab` skill：先重新載入 PetKit HA integration，再重啟 go2rtc。

```
CatCam 目前的半雲端串流路徑：

  YumShare Solo ──加密上傳──► PetKit 雲端 ──WHEP──► HA ──► go2rtc ──► 本網站
                                       ▲
                    斷流可能出現在裝置上傳、Agora 會話、
                    Home Assistant／go2rtc 上游或網絡路徑；須按當次日誌判斷
```

完全本地、毋須雲端的方案在技術上*可行*，但本專案尚未實作。它需要使用社群逆向
工程專案（例如 `petkit-local`／LocalKit），重新配置裝置連接本地替代伺服器。
該遷移另有獨立專案計劃，不屬於這個 repository 的範圍。

由於雲端 session 會中斷，後端設有 **stream watchdog**。它會以 24/7 pre-roll
buffer 片段的新鮮程度判斷直播是否正常，而不是只看 HA 能否連線；因為即使雲端
串流已停，HA 仍可能持續回報 `streaming`。停止收到畫面後，系統會：(a) 把
`/status` 的 `stream_online` 設為 `false`，以 `reason: stream_offline` 停用公開
餵食按鈕；(b) 若中斷持續一段時間，自動執行人工修復流程——重新載入 PetKit
integration 並重啟 go2rtc。修復亦設有速率限制，避免真正雲端故障時不斷重試。

## 技術組合

- **後端：** Python、FastAPI、Uvicorn、httpx、SQLite
- **前端：** SvelteKit（static adapter）、Vite
- **基礎設施：** Caddy（靜態檔案服務及 reverse proxy）、Cloudflare Tunnel、
  Home Assistant、go2rtc（把相機 WHEP 轉發成 WebSocket + MSE）

## 運行平台及資源

前後端一同運行在家中 Proxmox 的**單一 unprivileged LXC container**；沒有使用
Docker 或 Kubernetes，只使用 systemd services。Intel iGPU render node 會傳入
container，讓 go2rtc 以 **VAAPI 硬件進行 H264 編碼**，因此 CPU 使用量可以維持
在低水平。

| 項目 | 實際配置 | 實測閒置用量 |
| --- | --- | --- |
| Host | Proxmox VE 9.2、kernel 6.x | — |
| Container | Debian 13 (trixie) LXC | — |
| vCPU | 1 core | 約 16%（高峰主要來自 VAAPI 編碼） |
| RAM | 4 GB（遠高於需要） | 約 250 MB |
| Swap | 512 MB | 0 |
| 磁碟 | 8 GB volume | 約 2.8 GB（OS、venv 及 7 日影片） |
| GPU | 傳入 `/dev/dri/renderD128`（VAAPI） | — |

### 建議最低配置

4 GB RAM 遠高於實際需要，小型主機已足以運行。較實際的最低配置如下：

| 資源 | 最低配置 | 說明 |
| --- | --- | --- |
| **CPU** | **1 vCPU，並具備硬件影片編碼**（VAAPI／iGPU render node） | 主要負載是重新編碼直播。使用 VAAPI 時約佔 15% 單核；**沒有**硬件編碼時，軟件 H264 會用盡單核，建議改用 **2+ vCPU**。 |
| **RAM** | **512 MB**（1 GB 較充裕） | 實測約使用 250 MB，其餘作為緩衝及 page cache。 |
| **磁碟** | **約 4 GB** | 包含 OS、Python venv、SvelteKit build，以及滾動保存 7 日的 60 秒影片；實際用量會隨餵食次數增加。 |
| **OS** | 任何支援 systemd 的 Linux | 毋須 Docker，只使用一般 `systemd` units。 |
| **網絡** | 可連接 Home Assistant 及餵食機雲端；另需 reverse proxy 或 tunnel（本專案使用 Caddy + Cloudflare Tunnel）公開網站 | WebRTC media 不需要直接對外，只需開放 HTTPS／WSS。 |

簡單而言，**1 core、512 MB–1 GB RAM、數 GB 磁碟及支援 VAAPI 的 iGPU** 已經
足夠。其他必要設備包括 PetKit YumShare Solo 相機餵食機，以及一個 Home
Assistant instance。

## 快速開始

開發時可分別啟動前後端：

```bash
# 後端：詳見 catcam-backend/README.md
cd catcam-backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env        # 然後設定 HA_TOKEN
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8080

# 前端：詳見 catcam-frontend/README.md
cd catcam-frontend
cp .env.example .env
npm install
npm run dev                 # 啟動本機開發伺服器
```

## 設定及秘密資料

前後端都透過 `.env` 設定。每個資料夾都提供 `.env.example` 範本；把它複製成
`.env` 後填入自己的數值。真正的 `.env` 已加入 **git-ignore，永遠不會 commit**；
其中 Home Assistant long-lived access token 只會保存在後端 `.env`。

