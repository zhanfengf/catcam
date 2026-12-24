# CatCam 前端（SvelteKit 靜態網站）

純前端 SPA（繁中／英文雙語切換）：可切換 Roll Roll／花生直播、狀態、餵食按鈕、動態及錄影，以及
隱藏管理通道（連按 logo 5 次），讓主人繞過冷卻時間。建置結果是靜態檔案，
毋須 Node runtime；Caddy 會同時提供靜態檔案、反向代理後端 API，以及代理
go2rtc 嘅直播串流。

```
觀眾 → 正式站 → Caddy(:80, CT 114)
        ├─ /                                                      → 靜態 SvelteKit build
        ├─ /status /feed /admin/feed /admin/feed-test /admin/wet-food
        │  /admin/cooldown /admin/announcement /admin/auto-feed /admin/fasting
        │  /admin/fasting/clear /admin/history /recordings /activity → reverse_proxy 127.0.0.1:8080（FastAPI 後端）
        ├─ /clips/*                                                → 靜態檔（FastAPI 寫落去嘅 60 秒餵食片，唔經後端）
        └─ /camera/*                                                → reverse_proxy 127.0.0.1:1984（go2rtc，rewrite 做 /api/*）

花生分頁使用 `/pets/peanut/status|feed|activity|recordings` API，直播經
`/camera-peanut/ws?src=peanut_h264` 到獨立 go2rtc `:1985`。Preview 的按鈕只寫入
隔離資料庫；花生與 Roll Roll 倒數互不影響，沿用同一 Admin Cooldown 分鐘數。
正式站的新機出糧及錄影仍待受控驗收。

樓上卡片和樓上放大畫面另有旁邊鏡頭畫中畫，經
`/camera-side/ws?src=sidecam` 到獨立 go2rtc `:1986`。雙鏡頭首頁亦載入這條串流；
樓下單鏡頭頁不載入。小鏡頭斷線時顯示離線標籤，不影響兩部餵食機的直播和
餵食判斷。這個畫中畫只顯示在網頁，現有餵食錄影不會把它合成進片段。
正式版及 Preview 的 Caddy 均開放 `/camera-side/ws`，並要求 `src=sidecam`。

雙鏡頭頁解鎖 Admin 時不再跳去樓下；`OverviewAdminPanel.svelte` 會為
樓上與樓下各建一份管理狀態及 API 請求。兩邊各自提供出糧、模擬、罐頭、
預約、自動時段、禁食、PetKit 紀錄與進食標記。公告與 Cooldown 是共用設定，
集中顯示在兩欄下方；單鏡頭 Admin 畫面保留原有操作方式。
全站在線數同時顯示於雙鏡頭的全站設定及兩個單鏡頭 Admin 畫面，
每 15 秒更新；同一瀏覽器多分頁只計一次，45 秒沒有前景狀態請求後移除。
若 API 無法讀取，顯示「—」，不誤當 0。
雙鏡頭及獨立鏡頭的直播畫面右上角，分別顯示「花生 X 次／Roll Roll X 次」。
次數按今日 `feed_event` 的實際進食貓計算：預設歸來源餵食機、`other` 歸另一隻、
`both` 兩隻各計一次；包含罐罐，不重複計錄影完成提示。兩部機的動態都要讀取成功，
否則兩邊次數均顯示「—」，避免漏計跨機更正。
```

## 背景音樂

正式版及 Preview 背景音樂的原始母檔是 `static/music/City_winter.ogg`（Vorbis，113.98 秒）；
播放 `static/music/city-winter-10-percent.mp3`，音訊本身已衰減至原始振幅的
10%（約 −20 dB）。舊夏天曲目已從專案及目前網站目錄移走；
`Warm_Memory.ogg`、`warm-memory.mp3` 及
`warm-memory-10-percent.mp3` 保留作回復參考。日後調整音量應從原始 OGG
重新製作，避免重複壓低。iPhone Safari 不支援以 JavaScript
調整 `<audio>.volume`，所以音量直接處理在 MP3 檔案內，唔再依賴瀏覽器。
頁面載入後即嘗試循環播放；背景音樂使用獨立 `<audio>`，不等待直播畫面連接。
如果瀏覽器阻止有聲自動播放，訪客第一次真實點按頁面時會再嘗試播放。
直播畫面右上角、鏡頭重新整理掣左邊有圓形音樂掣：
播放時顯示喇叭，點按可暫停；暫停時顯示靜音喇叭，點按可恢復。手動暫停後，
其他頁面點按不會再自動開啟音樂。手機切去 Home 畫面、鎖屏或切換分頁時，
`visibilitychange` 會暫停音樂；返回頁面時只會嘗試恢復離開前正在播放的音樂。
如果瀏覽器阻止自動恢復，訪客可以點頁面或圓形音樂掣再播放。

## 雙鏡頭首頁（正式版及 Preview）

進入網站會同時顯示樓上（花生機）與樓下（Roll Roll 機）直播；電腦左右並排，
手機上下排列，樓上排先。每個鏡頭左下角有獨立訪客餵食掣，沿用該貓的公開時段、
禁食、罐頭預約、直播狀態與 Cooldown 限制。點任何一個鏡頭，進入該鏡頭的單鏡頭頁面，顯示相應
餵食按鈕、倒數與動態；左邊返回箭嘴可回雙鏡頭首頁。原有 `?pet=peanut`
連結仍可直接進樓上頁。
雙鏡頭及單鏡頭的訪客掣統一顯示「🍚 餵貓」（英文「🍚 Feed Cat」）；倒數仍跟各自鏡頭的貓獨立計算。
三個頁面的標題統一為「家下有寶直播」／「Family Treasure Live」，Preview 另有 `(dev)` 標示。
樓上／樓下單鏡頭切換會關閉舊串流並建立對應鏡頭的新播放器，避免畫面停留在上一部機。
正式站已實際確認兩條串流同時播放及單鏡頭來回切換；長時間負載仍待觀察。
雙鏡頭首頁、樓上與樓下頁面都顯示同一個「ⓘ」簡介按鈕，開啟現有的 Roll Roll 簡介。

單鏡頭頁左邊返回掣採用最初的簡單左箭嘴。Admin 解鎖後，兩部機的頁面
都會顯示「進食紀錄更正」，可翻看較早事件並選「還原預設」、「兩隻都食」或
「只記另一隻」。公開餵食動態會顯示已更正的進食標記；更正不會改倒數。
雙鏡頭首頁輸入 Admin 密碼時會先以簽署的唯讀請求驗證；成功後直接開樓下管理頁，
可用樓上／樓下切換掣管理兩部機。兩頁均有強制／模擬出糧、餵罐、預約、
禁食及自動餵食時段。Cooldown 分鐘數與公告全站共用；每隻貓的倒數獨立。
密碼錯誤則留在解鎖視窗顯示原因。
兩部機的節食設定各自獨立：哪部機開啟節食，該機在雙鏡頭首頁及放大畫面
都會顯示紅色「節食事態」圖，同時停用該機的訪客餵食掣；另一部機不受影響。

## 加入手機主畫面

主畫面圖示使用凱雯提供的兩隻貓插畫，原圖保存在
`assets/home-screen-icon-source.png`。已裁去透明外邊並加入實色底，輸出成
`apple-touch-icon-cats.png`（180×180）、`icon-cats-192.png`、`icon-cats-512.png`、
`icon-cats-maskable-512.png`（Android 適應圖示）與 `favicon-cats-64.png`。
`src/app.html` 連結 iPhone 圖示及 `manifest-cats.json`；manifest 設定短名稱
「家下有寶」與獨立視窗顯示，供手機「加入主畫面」使用。網站仍需網絡連線
觀看直播及操作餵食；目前沒有離線快取功能。
網址分享及未載入程式前的頁面 metadata 使用「家下有寶直播｜Roll Roll 與花生」，
Open Graph／Twitter 預覽圖為 `social-card-cats.jpg`（1200×630）；瀏覽器載入後的
頁面標題由 `+page.svelte` 顯示「家下有寶直播」。

## 直播畫面

正式版與 Preview 的雙鏡頭及單鏡頭頁面均已加入聖誕主題：`City_winter` 音樂、輕微六角雪花、
以 `#DB1A1A` 為主的紅色漸變按鈕、白色／淡紅背景和啡紅文字。雪花使用純 CSS
動畫，不接收點擊；手機減半為 12 朵，系統開啟「減少動態效果」時隱藏。
2026-12-31 00:00 HKT 起，畫面會回復平日配色、停雪，音樂轉回 `Warm_Memory`。
正式版已於 2026-12-22 部署；節後自動回復的時間判斷已在 Preview 模擬驗證，實際到期結果仍待核對。

「餵食錄影」視窗同時讀取樓上及樓下各自的 `/recordings` API，按錄影時間合併，
並以「鏡頭」欄標示來源；其中一部暫時讀取失敗時仍顯示另一部的錄影。

唔係靠 env 變數設定串流網址。流程係:go2rtc 用 WHEP 去 pull Home
Assistant 嘅 PetKit camera（經一個內部 Caddy proxy 注入 HA Bearer
token，因為 go2rtc 嘅 WHEP client 唔會自己帶 auth header），再用
WebSocket + MSE 經 `/camera/ws?src=petkit_h264` 重新 serve 出嚟。前端
用 `src/lib/video-rtc.js`（go2rtc 官方版本，原封不動 vendor 咗入嚟）
揸呢條 WS 連線，再喺 `+page.svelte` 用一個細 subclass `CatCamVideo`
蓋咗 `visibilityCheck`（iOS Safari 背景分頁會提早斷線嘅 bug，詳見
`my-homelab` skill 嘅 catcam 章節）。

左上角個時間唔係前端畫嘅——係 go2rtc 嗰邊用 ffmpeg 嘅 `drawtext` filter
直接燒錄入條串流度（設定喺 `catcam-backend/deploy/go2rtc/go2rtc.yaml`，
部署到 CT 114 嘅 `/opt/go2rtc/go2rtc.yaml`）。前端呢邊淨係有個
`.stage-refresh` 掣同 `.stage-watermark`，冇 clock 相關嘅 state。

## 秘密管理通道

連續撳 logo 5 次會彈一個密碼 modal。密碼就係後端嘅 `ADMIN_TOKEN`。解鎖
之後,前端用 Web Crypto（`crypto.subtle`）對請求做 HMAC-SHA256 簽名,解鎖
之後有幾個功能：

開發版部署在 Preview 環境，使用獨立 Backend／DB。當 `/status`
回傳 `preview_mode: true`，頁頂會固定顯示「模擬環境」警告；所有餵食按鈕只建立
測試紀錄，不會接觸真正餵食機。Preview 可共用唯讀直播畫面，方便用真實版面測試。

- `POST /admin/feed`：繞過當刻嘅冷卻時間同開放時段直接餵；成功出糧後會由
  嗰一刻重新開始目前公開 cooldown，但唔計落「訪客餵食咗」次數。如果強制餵
  發生喺一個自動餵食時段內，該時段會即時標記為已完成，結束時唔會重複出糧。
  強制餵完會自動 reload 返個紀錄清單。
- `POST /admin/feed-test`（🧪 模擬訪客出糧）：同樣繞過規則,一樣真係出糧、
  一樣會觸發餵食錄影,但用嚟測試成條 pipeline 行唔行得通,唔係代訪客餵——
  `feed_log` 入面用 `admin_test:` 標記,同 `/admin/feed` 嘅 `admin:` 分開,
  唔計落「訪客餵食咗」，亦唔會改動公開冷卻倒數。
- `POST /admin/wet-food`（🥫🐟 餵罐罐）：記錄主人親手餵罐頭，唔 call Home
  Assistant、唔會令 PetKit 出乾糧、唔會錄影。成功後即時新增
  `feed_event.source="admin_wet_food"`、由當刻重新計目前公開 cooldown；如果
  位於自動餵食時段，該時段會即時標記完成。按下後前端立即 reload
  `/activity`，所以所有開住頁面嘅訪客最遲亦會喺原本 30 秒 poll 內見到。
- `GET/POST /admin/wet-food-reservation`（🥫 預留罐頭餐）：選指定香港日期、開始與結束時間；每個日期最多一段，長度 15–120 分鐘。餐前按目前 cooldown 禁止公開及相撞嘅自動出糧；時間不足時後端拒絕並提示最早開始時間。可編輯或經 `/admin/wet-food-reservation/cancel` 取消。Preview 會模擬完整規則，但不接觸真實餵食機。
- `POST /admin/announcement`（📢 公告欄）：一個 textarea + 儲存掣,設定/清空
  訪客一入站就見到嘅公告彈窗文字（留空即隱藏）。
- `POST /admin/cooldown`（⏱️ 公開餵食間隔）：百位、十位、個位三個原生選擇器
  合成 `120–240` 分鐘。儲存後現有倒數立即按原本 `last_fed_at` 重新計算；Frontend
  會限制有效組合，Backend 亦會拒絕範圍外或非整數請求。新增 Admin API 時亦要同步
  更新兩份 Caddyfile 的 `@api path` 白名單，否則請求會誤落到 SPA fallback，畫面只會
  顯示儲存失敗而 Backend 完全收不到請求。
- `POST /admin/auto-feed`（🤖 自動餵食時段）：以手機原生 `time` picker 增刪最多
  10 個安全網時段。每段開始必須早過結束、唔可以跨午夜，結束最遲 `22:59`；前端
  即時提示，後端亦會二次驗證，無效 API 請求回傳 `422`。每個時段完結時，如果
  冇人餵過就自動餵一份，並喺餵食動態出一條 🤖 系統訊息；自動餵會開始目前
  公眾冷卻，但唔計落「訪客餵食咗」。新加入但今日已完結嘅時段由聽日生效，避免
  儲存後突然追補；儲存亦會清走 `auto_feed_handled` 已取消時段嘅舊 key。
- `GET /admin/history`：顯示今日 PetKit 裝置本身偵測到嘅每次出糧時間
  （唔係呢個網站自己嘅紀錄——網站觸發嘅餵食最終都會出現喺呢度，所以冇需要
  分開顯示兩份清單）。紀錄標題有個手動重新整理掣，因為 PetKit 雲端同步仍然
  可能有幾秒至幾分鐘延遲。

Token 存喺 `localStorage`，唔會傳明文密碼。

### iPhone 日期／時間輸入欄排版備忘

2026-11-04：預留罐頭餐的日期欄在 iPhone Safari／Chrome 比開始、結束時間欄稍闊；Android Chrome 三欄等闊。這與 [WebKit Bug 301648](https://bugs.webkit.org/show_bug.cgi?id=301648) 記錄的 iOS 日期／時間輸入欄在 `width: 100%` 加 `padding` 時可能超出預期寬度的現象吻合。修正集中在 `src/routes/+page.svelte` 的 `.wet-reservation-grid`：使用 `box-sizing: border-box`，並只在 `@supports (-webkit-touch-callout: none)` 下移除日期 input 的 padding、稍微收窄及調整高度；日期值另用 `::-webkit-date-and-time-value` 置中。開始／結束時間 input 保留原有高度及內距；曾經把 iOS 修正套到所有 input，令時間欄高度改變。正式版重新載入後，iPhone Mirroring 已確認三欄外框左右對齊、高度一致且文字置中。日後遇到相似問題，先對照外框闊度、高度及內部文字位置，分別驗證 iOS 與 Android，勿只憑桌面瀏覽器判斷。

## 餵貓掣狀態 + 公告彈窗

`GET /status` 嘅 `can_feed` + `reason` 決定餵貓掣顯示乜(`ok` / `cooldown` /
`outside_hours` / `ha_offline` / `stream_offline`)——`ha_offline` 係後端獨立
背景 poll 緊 HA 嘅結果,同鏡頭個 LIVE/離線 badge(`cameraConnected`,睇
WebSocket 連線狀態)係兩件完全唔同嘅嘢,唔好搞混。狀態截圖喺根目錄 README。

`stream_offline` 係後端「串流看門狗」嘅判斷:PetKit 雲端 WHEP 斷流時,HA 仍然
報 `streaming`,所以淨靠 `ha_offline` 捉唔到——後端改為睇 24/7 buffer 有冇
新鮮片段嚟判斷真係有冇畫面,冇畫面時 `can_feed` 變 `false`、`reason` 做
`stream_offline`,餵貓掣 disable 兼顯示「📷 直播中斷,暫時餵唔到」(睇唔到隻貓
就唔好餵）。詳見 `catcam-backend/README.md` 嘅「串流看門狗」一節。

公告彈窗(`status.announcement`)一入站有內容就自動彈出,用返同秘密通道
登入 modal 一樣嘅 `.modal`/`.modal-backdrop` 樣式。撳右上角 ✕ 關閉會將
**嗰句實際文字**(唔係單純一個 boolean)存入 `localStorage`
(`catcam_announcement_dismissed`),所以如果之後公告內容改咗,訪客會再見到
新彈窗——唔會因為之前撳過「關閉」就永遠見唔返。

## 餵食動態欄（兩段式）

雙鏡頭總覽在兩個直播畫面下方顯示今日合併餵食動態：同時讀取樓下
`GET /activity` 與樓上 `GET /pets/peanut/activity`，每條標示樓層，按時間
由舊至新排列，並保留已完成錄影的重播連結。每 30 秒更新；總覽餵食成功後立即
更新。一邊暫時讀取失敗時仍顯示另一邊紀錄與提示。單鏡頭頁面維持各自的動態欄。
兩個鏡頭在總覽的「直播中」下方、單鏡頭影像右上角控制掣下方顯示今日餵食次數，直接計該機當日
`feed_event` 的事件數，不把同一事件的錄影完成提示重複計算；API 失敗時顯示「—」。
次數顯示已部署 Preview 及正式版；實測兩邊數字與各自 `/activity` 的今日事件筆數一致。
獨立鏡頭的次數已移入直播影像右上角，頁首不再重複顯示。

直播畫面右邊一欄「餵食動態」（闊芒 ≥1100px 並排，窄芒疊喺畫面下面），唯讀，
資料來自 `GET /activity`。每一次餵食機真實出糧會出**兩條**訊息：先喺偵測到嗰刻出
「🍚 餵咗 Roll Roll 錄影整緊…」，約一分鐘後錄影整好再出「📹 錄影好咗，睇返
錄影 ›」（撳得，用返同資料卡一樣嘅 `/clips/<filename>.mp4` lightbox 播放器）。

前端攞到 `events`（每個係 `{fed_at, clip, clip_ready_at}`）之後，用
`activityLines` 把每個事件展開成兩行——`fed_at` 出「餵咗」行、有 `clip` 先
多出一行「錄影好咗」——再按時間**舊到新**排（聊天式，最舊喺頂、最新喺底），
所以一對「餵咗 → 錄影好咗」由上往下順住讀；個欄亦會喺有新提示時**自動捲到底**
（`afterUpdate` 裡只喺行數真係變咗先捲，唔會同捲返上去睇舊紀錄嘅用戶打交）。
提示多過個欄高度就出 scrollbar，只顯示當日嘅事件（每日 reset）。未有 `clip`
嗰陣先顯示「錄影整緊…」同唔畀撳；一有 `clip` 就淨低
可撳嗰條帶 link。每 30 秒 poll 一次（錄影本身都要成分鐘先 render 好，唔使更
密）。因為係行 `times_dispensed` 信號，連 PetKit app、機身掣、自動餵都影得到，
唔止網站觸發嘅餵食。如果某個事件係排程**自動餵食**（後端標 `source: "auto"`、
`note` 係對應時段），個「餵咗」行就會換成 🤖「冇人喺 07:00-07:30 餵 Roll Roll，
自動餵咗一份乾糧。下次可以餵：180 分鐘後」（數字按目前設定），之後一樣有
「📹 錄影好咗」嗰條。
`feed_event` 由後端重啟嗰刻先開始記，之前嘅餵食唔會追溯。

`source="admin_wet_food"` 係例外：佢代表主人喺廚房親手餵罐頭，冇 PetKit
dispense、冇錄影。前端只顯示一條「🥫🐟 啱啱餵咗 Roll Roll 食罐罐」，唔會
顯示「錄影整緊…」；亦唔會出現喺只讀 PetKit `times_dispensed` 嘅「今日餵食紀錄」。

## 資料卡（ⓘ）

標題旁邊個 ⓘ 掣彈一個公開嘅資料 modal:名、出生資訊、Instagram 連結(inline
SVG 畫嘅相機圖示，`hover` 會連埋外框一齊變返 `--accent-strong` 綠色)、簡介、
相片 gallery(5 張，`static/photos/` 入面，撳相可以放大做 lightbox，再撳一下
返去資料卡)。相片原圖(iPhone 拍嘅)上載前要用 `magick -auto-orient -resize
-strip` 處理過，**一定要去晒 EXIF/GPS**先至放得（公開網站，原圖會洩露屋企
位置）。

資料卡入面仲有一行「餵食錄影」，撳開會攞 `GET /recordings`（公開，唔使
token），個清單用 Lattice `ex-data-table-cell` 樣式（canvas 底、
surface-soft 表頭、hairline 行線），撳某一行會播返條 `/clips/<filename>.mp4`
（lightbox 入面用 `<video controls autoplay>`，撳背景關閉）。呢個同
「今日餵食紀錄」（`/admin/history`，收埋喺秘密通道）係兩樣嘢 —— 一個係公開
嘅 60 秒片，一個係管理員先睇到嘅時間清單。

## 雙語

`translations.zh` / `translations.en` 兩個字典,全站文字（包括提示句、按鈕、
toast）都跟住切換,唔係中英對照同時顯示。

首次訪客嘅語言用 `detectLang()` 睇 `navigator.languages`——任何 `zh*`
（zh-HK/zh-TW/zh-CN…）→ 繁中,其餘 → 英文,即係跟訪客自己部機嘅語言設定,
唔再一律硬繁中。優先次序：**`localStorage` 手動揀過 > 瀏覽器語言 > fallback
繁中**，所以自動偵測只決定「第一次」睇邊種,訪客撳過切換之後永遠用返佢揀嘅
（存喺 `localStorage`）。呢個係睇瀏覽器語言偏好,唔係 Geo-IP 地理位置——一個
香港人部機設咗英文,佢會見英文（反映佢想睇乜,而唔係人喺邊）。

## 建置（可以喺 macOS 或 CT 內做）

```bash
cd catcam-frontend
cp .env.example .env      # 通常留空即可（同源）
npm install
npm run build              # 產出 build/ 資料夾
```

改完 `.env` 要**重新 `npm run build`**(Vite 喺 build 時 inline 呢啲值)。

## 部署到 CT 114（catcam）

```bash
# macOS build 完，打包送上 Proxmox host，再經 pct push/exec 入 CT
COPYFILE_DISABLE=1 tar -czf /tmp/catcam-frontend-build.tar.gz -C build .
scp /tmp/catcam-frontend-build.tar.gz root@upsn150-pve:/tmp/

ssh root@upsn150-pve "
  pct push 114 /tmp/catcam-frontend-build.tar.gz /tmp/catcam-frontend-build.tar.gz
  pct exec 114 -- bash -lc '
    mkdir -p /opt/catcam-frontend/build.new &&
    tar -xzf /tmp/catcam-frontend-build.tar.gz -C /opt/catcam-frontend/build.new &&
    mv /opt/catcam-frontend/build /opt/catcam-frontend/build.old 2>/dev/null;
    mv /opt/catcam-frontend/build.new /opt/catcam-frontend/build &&
    systemctl reload caddy
  '
"
```

`Caddyfile`（repo 根同 `deploy/` 都有一份，內容要保持一致，**改完兩份都要
部署去 CT 114 先生效**）——之前試過淨係改本地 repo 冇部署，新 endpoint
response 靜默跌去 SPA fallback，攞住 HTML 當 JSON parse，前端顯示完全
唔相關嘅錯誤）已經設定好 `/` serve 靜態 build、`/status /feed /health
/admin/feed /admin/feed-test /admin/wet-food /admin/announcement /admin/auto-feed
/admin/fasting /admin/fasting/clear /admin/history /recordings /activity` 代理去後端、
`/clips/*` 直接 serve 後端寫落 CT 本機嘅餵食片、
`/camera/*` 代理去 go2rtc。CT 入面要裝 Caddy(見官方 apt repo 說明)同
go2rtc,並喺 Cloudflare Tunnel 加一條由正式站網域指向 CT 114 port `80` 嘅 route。
新增任何一個 `/admin/*` endpoint,呢度嘅路由清單都要
同步加返,唔係得 `app/main.py` 加個 route 就夠。

## 本機預覽（開發用）

```bash
npm run dev        # 啟動本機開發伺服器，會打你 VITE_API_BASE 設定嘅後端
```

開發時把 `VITE_API_BASE` 設成後端可達位址，
並記得後端 `.env` 的 `CORS_ORIGINS` 要允許本機開發伺服器嘅 origin。
本機冇 go2rtc 嘅話,直播畫面會顯示連線中/連唔到,唔影響餵貓功能測試。

## 設計風格

色票同 CSS 變數（`src/app.css`）係跟個人設計系統參考文件
（Lattice light variant）對出嚟嘅 token，唔係隨便揀顏色。改色前先睇
嗰份參考文件有冇現成 token 可以用，唔好自己加新色碼。
