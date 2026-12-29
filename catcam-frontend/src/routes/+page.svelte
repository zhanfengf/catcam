<script>
  import PrivacyScreen from '$lib/PrivacyScreen.svelte';
  import PrivacyControls from '$lib/PrivacyControls.svelte';
  import { cameraPrivacy, setCameraPrivacy } from '$lib/api.js';
  import AwayButton from '$lib/AwayButton.svelte';
  import { onMount, onDestroy, afterUpdate, tick } from 'svelte';
  import '../app.css';
  import { getStatus, feed, adminFeed, adminFeedTest, adminWetFood, adminGetWetReservation, adminSaveWetReservation, adminCancelWetReservation, adminSetAnnouncement, adminSetCooldown, adminSetAutoFeed, adminSetFasting, adminClearFasting, adminHistory, adminOnlineCount, adminFeedEvents, adminSetFeedEventEaters, getRecordings, getActivity } from '$lib/api.js';
  import { VideoRTC } from '$lib/video-rtc.js';
  import OverviewAdminPanel from '$lib/OverviewAdminPanel.svelte';
  import Snowfall from '$lib/Snowfall.svelte';
  import { isChristmasTheme } from '$lib/christmas-theme.js';

  const ADMIN_TOKEN_KEY = 'catcam_admin_token';
  const LANG_KEY = 'catcam_lang';

  const ROLL_ROLL_NAME = 'Roll Roll';
  const INSTAGRAM_URL = 'https://www.instagram.com/familieskhm';
  const INSTAGRAM_HANDLE = '@familieskhm';
  // fill in once a real Roll Roll highlight video is ready — the
  // "今集精華" section stays hidden until this is set
  const HIGHLIGHT_VIDEO_URL = '';
  const PHOTOS = [
    '/photos/rollroll-1.jpg',
    '/photos/rollroll-2.jpg',
    '/photos/rollroll-3.jpg',
    '/photos/rollroll-4.jpg',
    '/photos/rollroll-5.jpg'
  ];

  const translations = {
    zh: {
      title: '家下有寶直播',
      homeTitle: '家下有寶直播',
      bothCameras: '雙鏡頭',
      backToCameras: '返回雙鏡頭',
      eaterEditTitle: '🐾 進食紀錄更正',
      eaterEditHint: '按實際見到邊隻貓食嚟標記；餵食機來源同 Cooldown 唔會改變。',
      eaterDefault: (name) => `預設歸類：${name}`,
      eaterMarked: (name) => `已標記進食：${name}`,
      eaterRefresh: '重新整理進食紀錄',
      eaterModeSource: (name) => `還原預設（${name}）`,
      eaterModeBoth: '兩隻都食',
      eaterModeOther: (name) => `只記 ${name}`,
      eaterRestore: '還原預設',
      eaterCorrected: (names) => `已更正進食記錄：${names}`,
      eaterSave: '儲存更正',
      eaterSaved: '進食記錄已更正',
      eaterSaveFailed: '更正失敗',
      eaterLoadMore: '載入較早紀錄',
      eaterEmpty: '呢部機暫時未有出糧紀錄。',
      cameraDownstairs: '樓下',
      cameraUpstairs: '樓上',
      sideCamera: '旁邊鏡頭',
      sideCameraOffline: '旁邊鏡頭離線',
      siteSettings: '全站設定',
      openCamera: (name) => `放大 ${name} 直播`,
      peanutTitle: '家下有寶直播',
      petRoll: 'Roll Roll',
      petPeanut: '花生',
      peanutAmount: (n) => n === 1 ? '10g' : `${n} 份`,
      peanutActivityFedMsg: '🍚 啱啱餵咗花生',
      previewBanner: '模擬環境｜所有餵食只寫入測試資料，不會控制真正餵食機',
      live: '直播中',
      liveOffline: '離線',
      feedBtnFeeding: '餵緊…',
      feedBtnReady: '🍚 餵貓',
      fedToday: '訪客餵食咗',
      onlineVisitors: '目前在線',
      onlineUnit: '人',
      cameraFeedCount: (petId, count) => `${petId === 'peanut' ? '花生' : 'Roll Roll'} ${count ?? '—'} 次`,
      times: '次',
      hintLine1: (min, amount) => `每 ${min} 分鐘可以餵一次（${amount}），`,
      hintLine2: (close, name) => `夜晚 ${close} 之後 ${name} 要瞓覺喇 🌙`,
      overviewSleep: (close) => `夜晚 ${close} 之後 花生和Roll Roll 要瞓覺喇 🌙`,
      hintLine3: (open, close) => `每日 ${open} - ${close} 開放`,
      connErr: '連唔到伺服器，遲啲再試',
      fedFallback: '餵咗喇！🐱',
      cantFeedFallback: '而家餵唔到',
      feederOffline: '🔌 餵食機離線',
      streamOffline: '📷 直播中斷，暫時餵唔到',
      fastingBtn: '🍽️ Roll Roll 節食緊，暫時唔餵得',
      peanutFastingBtn: '🍽️ 花生節食緊，暫時唔餵得',
      fastingSectionTitle: '🍽️ 節食模式',
      awayTitle: '🚪 貓在別房',
      awayClear: '解除「貓在別房」',
      awayOn: '已開啟「貓在別房」',
      awayOff: '已解除「貓在別房」',
      fastingStartBtn: '開始節食',
      fastingStarting: '設定緊…',
      fastingStarted: '節食模式已開啟！🍽️',
      fastingStartFail: '設定失敗',
      fastingClearBtn: '🍚 還原餵食',
      fastingClearing: '還原緊…',
      fastingCleared: '已還原餵食！🍚',
      fastingClearFail: '還原失敗',
      secretTitle: '秘密通道',
      secretSub: '輸入密碼解鎖管理工具',
      pwPlaceholder: '輸入密碼',
      unlockBtn: '解鎖',
      unlockingBtn: '驗證緊…',
      adminDownstairsLink: '管理工具喺樓下頁',
      unlockedToast: '已解鎖秘密通道 🔓',
      lockedToast: '已鎖返',
      adminFeedReady: '🔓 強制餵貓（繞過規則）',
      adminFeedFeeding: '強制餵緊…',
      adminFedFallback: '強制餵咗喇！🔓🐱',
      adminTestReady: '🧪 模擬訪客出糧（唔計統計）',
      adminTestFeeding: '模擬出糧緊…',
      adminTestFallback: '模擬出糧完成，冇影響真實統計！🧪🐱',
      wetFoodReady: '🥫🐟 餵罐罐（唔出乾糧）',
      wetFoodFeeding: '記錄罐罐緊…',
      wetFoodFallback: '記低咗今餐罐罐！🥫🐱',
      wetReservationTitle: '🥫 預留罐頭餐',
      wetReservationHint: '每個香港日期只預留一次，時段 15–120 分鐘。餐前會按目前 Cooldown 暫停訪客及相撞嘅自動出糧。',
      wetReservationDate: '日期',
      wetReservationStart: '開始',
      wetReservationEnd: '結束',
      wetReservationSave: '儲存預約',
      wetReservationCancel: '取消預約',
      wetReservationSaved: '罐頭餐已預留！🥫',
      wetReservationCancelled: '已取消罐頭餐預約',
      wetReservationEmpty: '未有預約罐頭餐。',
      wetReservationBlocked: 'RollRoll等下食罐罐',
      wetReservationInWindow: 'RollRoll食罐罐時間',
      peanutWetReservationBlocked: '花生等下食罐罐',
      peanutWetReservationInWindow: '花生食罐罐時間',
      wetReservationEdit: '改時間',
      wetReservationCancelledByFeed: '已出乾糧，罐頭餐預約取消',
      wetReservationCancelledByCooldown: 'Cooldown 已更新；餐前禁糧時間不足，罐頭餐預約取消',
      announcementSectionTitle: '📢 公告欄',
      announcementPlaceholder: '輸入公告內容，留空即係唔顯示',
      announcementSaveBtn: '儲存公告',
      announcementSaving: '儲存緊…',
      announcementSaved: '公告已更新！📢',
      announcementSaveFail: '儲存失敗',
      announcementBtnLabel: '睇公告',
      cooldownSectionTitle: '⏱️ 公開餵食間隔',
      cooldownHint: '設定 120 至 240 分鐘；儲存後會立即重新計算現有倒數。',
      cooldownHundredsLabel: '百位',
      cooldownTensLabel: '十位',
      cooldownOnesLabel: '個位',
      cooldownMinutesUnit: '分鐘',
      cooldownSaveBtn: '儲存 Cooldown',
      cooldownSaving: '儲存緊…',
      cooldownSaved: (min) => `Cooldown 已更新為 ${min} 分鐘！⏱️`,
      cooldownSaveFail: 'Cooldown 儲存失敗',
      autoFeedSectionTitle: '🤖 自動餵食時段',
      autoFeedHint: '揀開始及結束時間；結束最遲 22:59，時段唔可以跨午夜。時段完結時如果冇人餵過，就自動餵一份。',
      autoFeedStartLabel: '開始',
      autoFeedEndLabel: '結束',
      autoFeedAddBtn: '新增時段',
      autoFeedRemoveBtn: '刪除時段',
      autoFeedEmpty: '未設定自動餵食時段。',
      autoFeedInvalid: '請確認每段都有開始及結束時間、開始早過結束，而且結束時間不遲過 22:59。',
      autoFeedDuplicate: '相同時段只需要設定一次。',
      autoFeedLimit: '最多可以設定 10 個時段。',
      autoFeedSaveBtn: '儲存時段',
      autoFeedSaving: '儲存緊…',
      autoFeedSaved: '自動餵食時段已更新！🤖',
      autoFeedStartsTomorrow: (windows) => `已儲存；今日已完結嘅新時段會由聽日生效：${windows.join('、')}`,
      autoFeedSaveFail: '儲存失敗',
      activityAutoMsg: (w, min) => `🤖 冇人喺 ${w} 餵 Roll Roll，自動餵咗一份乾糧。下次可以餵：${min} 分鐘後`,
      wrongPwFallback: '密碼唔啱或者已過期',
      adminLockBtn: '🔒 鎖返',
      refreshLabel: '重新整理鏡頭',
      musicPlay: '開啟背景音樂',
      musicPause: '暫停背景音樂',
      durH: (h, m) => `${h} 小時 ${m} 分鐘`,
      durM: (m, s) => `${m} 分 ${s} 秒`,
      durS: (s) => `${s} 秒`,
      historyTitle: '今日餵食紀錄（PetKit）',
      historyNote: '裝置本身偵測到嘅每次出糧，包括網站、App、機身按鈕、排程自動餵。PetKit 雲端同步有延遲，啱啱出糧可能要等幾分鐘先顯示',
      historyLoading: '載入緊…',
      historyEmpty: '暫時冇紀錄',
      historyError: '攞唔到紀錄',
      historyRefresh: '重新整理紀錄',
      infoLabel: 'Roll Roll 資料',
      infoSubtitle: '2025年8月生・香港🇭🇰',
      infoBio: '哈囉～我係Roll Roll，2025年8月喺香港出世嘅捲耳貓BB 一隻，在2026年4月見到媽媽，收編了媽媽。最鍾意瞓覺、食嘢同俾人摸頭。你而家睇緊嘅就係我屋企，鏡頭直接對住我嘅食盆，等緊你嚟探我！',
      infoFeedTitle: '🍚 餵我',
      infoFeedText: (min) => `撳「餵貓」掣就會自動餵我食一份乾糧。但係唔好餵太多啊：每 ${min} 分鐘先可以餵一次，每日 07:00 - 23:59（香港時間）開放，夜晚我要瞓覺㗎～`,
      infoPhotosTitle: '📷 影過嘅相',
      infoHighlightTitle: '📺 今集精華',
      recordingsRowTitle: '餵食錄影',
      recordingsRowSub: '睇返樓上同樓下餵食嘅短片',
      recordingsTitle: '餵食錄影',
      recordingsSub: '最近 7 日嘅 60 秒短片',
      recordingsLoading: '載入緊…',
      recordingsEmpty: '暫時冇錄影',
      recordingsError: '攞唔到錄影',
      recordingsColTime: '時間',
      recordingsColCamera: '鏡頭',
      recordingsPartialError: (name) => `${name}錄影暫時載入唔到`,
      activityTitle: '餵食動態',
      overviewActivityTitle: '今日餵食動態（樓上＋樓下）',
      activityPartialError: (name) => `暫時讀唔到${name}動態，以下係另一邊紀錄。`,
      activitySystem: '系統 / system',
      activityFedMsg: '🍚 啱啱餵咗 Roll Roll',
      activityWetFoodMsg: '🥫🐟 啱啱餵咗 Roll Roll 食罐罐',
      peanutActivityWetFoodMsg: '🥫🐟 啱啱餵咗花生食罐罐',
      peanutActivityAutoMsg: (w, min) => `🤖 冇人喺 ${w} 餵花生，自動餵咗一份乾糧。下次可以餵：${min} 分鐘後`,
      activityFedPending: '錄影整緊…',
      activityClipMsg: '📹 錄影好咗',
      activityWatch: '睇返錄影',
      activityLoading: '載入緊…',
      activityEmpty: '暫時仲未有餵食紀錄',
      activityError: '攞唔到動態'
    },
    en: {
      title: 'Family Treasure Live',
      peanutTitle: 'Family Treasure Live',
      homeTitle: 'Family Treasure Live',
      bothCameras: 'Both cameras',
      backToCameras: 'Back to both cameras',
      eaterEditTitle: '🐾 Correct who ate',
      eaterEditHint: 'Mark who you saw eat. The feeder source and cooldown stay unchanged.',
      eaterDefault: (name) => `Default classification: ${name}`,
      eaterMarked: (name) => `Marked as eaten by: ${name}`,
      eaterRefresh: 'Refresh eating records',
      eaterModeSource: (name) => `Default (${name})`,
      eaterModeBoth: 'Both cats ate',
      eaterModeOther: (name) => `${name} only`,
      eaterRestore: 'Restore default',
      eaterCorrected: (names) => `Eating record corrected: ${names}`,
      eaterSave: 'Save correction',
      eaterSaved: 'Eating record updated',
      eaterSaveFailed: 'Could not update record',
      eaterLoadMore: 'Load older records',
      eaterEmpty: 'No feed events for this feeder yet.',
      cameraDownstairs: 'Downstairs',
      cameraUpstairs: 'Upstairs',
      sideCamera: 'Side camera',
      sideCameraOffline: 'Side camera offline',
      siteSettings: 'Site-wide settings',
      openCamera: (name) => `Open ${name} live view`,
      petRoll: 'Roll Roll',
      petPeanut: 'Peanut',
      peanutAmount: (n) => n === 1 ? '10g' : `${n} portions`,
      peanutActivityFedMsg: '🍚 Peanut was just fed',
      previewBanner: 'PREVIEW｜All feeds use test data and never control the real feeder',
      live: 'LIVE',
      liveOffline: 'Offline',
      feedBtnFeeding: 'Feeding…',
      feedBtnReady: '🍚 Feed Cat',
      fedToday: 'Fed by visitors',
      onlineVisitors: 'Online now',
      onlineUnit: 'people',
      cameraFeedCount: (petId, count) => `${petId === 'peanut' ? 'Peanut' : 'Roll Roll'}: ${count ?? '—'} feeds`,
      times: 'times',
      hintLine1: (min, amount) => `Feed once every ${min} min (${amount}),`,
      hintLine2: (close, name) => `${name} sleeps after ${close} 🌙`,
      overviewSleep: (close) => `Peanut and Roll Roll sleep after ${close} 🌙`,
      hintLine3: (open, close) => `Available ${open} - ${close} HK time`,
      connErr: "Can't connect, try again later",
      fedFallback: 'Fed! 🐱',
      cantFeedFallback: "Can't feed right now",
      feederOffline: '🔌 Feeder Offline',
      streamOffline: '📷 Stream down — can’t feed now',
      fastingBtn: '🍽️ Roll Roll is fasting — feeding paused',
      peanutFastingBtn: '🍽️ Peanut is fasting — feeding paused',
      fastingSectionTitle: '🍽️ Fasting Mode',
      awayTitle: '🚪 Cats in another room',
      awayClear: 'Clear away mode',
      awayOn: 'Away mode on',
      awayOff: 'Away mode off',
      fastingStartBtn: 'Start Fasting',
      fastingStarting: 'Setting…',
      fastingStarted: 'Fasting mode on! 🍽️',
      fastingStartFail: 'Failed to set',
      fastingClearBtn: '🍚 Resume Feeding',
      fastingClearing: 'Resuming…',
      fastingCleared: 'Feeding resumed! 🍚',
      fastingClearFail: 'Failed to resume',
      secretTitle: 'Secret Channel',
      secretSub: 'Enter password to unlock admin tools',
      pwPlaceholder: 'Password',
      unlockBtn: 'Unlock',
      unlockingBtn: 'Checking…',
      adminDownstairsLink: 'Admin tools are on the downstairs page',
      unlockedToast: 'Secret channel unlocked 🔓',
      lockedToast: 'Locked',
      adminFeedReady: '🔓 Force Feed (bypass rules)',
      adminFeedFeeding: 'Force feeding…',
      adminFedFallback: 'Force fed! 🔓🐱',
      adminTestReady: '🧪 Simulate Visitor Feed (not counted)',
      adminTestFeeding: 'Simulating feed…',
      adminTestFallback: 'Simulated feed done, no effect on real stats! 🧪🐱',
      wetFoodReady: '🥫🐟 Feed Wet Food (no kibble)',
      wetFoodFeeding: 'Logging wet food…',
      wetFoodFallback: 'Wet-food meal logged! 🥫🐱',
      wetReservationTitle: '🥫 Reserve wet-food meal',
      wetReservationHint: 'One reservation per Hong Kong date, 15–120 minutes. Public and overlapping auto-feeds pause during the cooldown before the meal.',
      wetReservationDate: 'Date',
      wetReservationStart: 'Start',
      wetReservationEnd: 'End',
      wetReservationSave: 'Save reservation',
      wetReservationCancel: 'Cancel reservation',
      wetReservationSaved: 'Wet-food meal reserved! 🥫',
      wetReservationCancelled: 'Wet-food reservation cancelled',
      wetReservationEmpty: 'No wet-food reservation.',
      wetReservationBlocked: 'Roll Roll will have wet food soon',
      wetReservationInWindow: 'Roll Roll wet-food meal time',
      peanutWetReservationBlocked: 'Peanut will have wet food soon',
      peanutWetReservationInWindow: 'Peanut wet-food meal time',
      wetReservationEdit: 'Edit time',
      wetReservationCancelledByFeed: 'Kibble dispensed; wet-food reservation cancelled',
      wetReservationCancelledByCooldown: 'Cooldown updated; wet-food reservation cancelled because the preparation time is too short',
      announcementSectionTitle: '📢 Announcement',
      announcementPlaceholder: 'Announcement text, leave empty to hide it',
      announcementSaveBtn: 'Save announcement',
      announcementSaving: 'Saving…',
      announcementSaved: 'Announcement updated! 📢',
      announcementSaveFail: 'Save failed',
      announcementBtnLabel: 'View announcement',
      cooldownSectionTitle: '⏱️ Public feed interval',
      cooldownHint: 'Set 120 to 240 minutes. Saving immediately recalculates the current countdown.',
      cooldownHundredsLabel: 'Hundreds digit',
      cooldownTensLabel: 'Tens digit',
      cooldownOnesLabel: 'Ones digit',
      cooldownMinutesUnit: 'minutes',
      cooldownSaveBtn: 'Save Cooldown',
      cooldownSaving: 'Saving…',
      cooldownSaved: (min) => `Cooldown updated to ${min} minutes! ⏱️`,
      cooldownSaveFail: 'Failed to save cooldown',
      autoFeedSectionTitle: '🤖 Auto-feed windows',
      autoFeedHint: 'Choose start and end times. End by 22:59; windows cannot cross midnight. If no one feeds, one portion is dispensed when the window ends.',
      autoFeedStartLabel: 'Start',
      autoFeedEndLabel: 'End',
      autoFeedAddBtn: 'Add window',
      autoFeedRemoveBtn: 'Remove window',
      autoFeedEmpty: 'No auto-feed windows set.',
      autoFeedInvalid: 'Give every window a start and end, with start before end and end no later than 22:59.',
      autoFeedDuplicate: 'Each window only needs to be added once.',
      autoFeedLimit: 'You can set up to 10 windows.',
      autoFeedSaveBtn: 'Save windows',
      autoFeedSaving: 'Saving…',
      autoFeedSaved: 'Auto-feed windows updated! 🤖',
      autoFeedStartsTomorrow: (windows) => `Saved. New windows that already ended today start tomorrow: ${windows.join(', ')}`,
      autoFeedSaveFail: 'Save failed',
      activityAutoMsg: (w, min) => `🤖 No one fed Roll Roll during ${w}, auto-fed a portion. Next feed in ${min} min`,
      wrongPwFallback: 'Wrong password or expired',
      adminLockBtn: '🔒 Lock',
      refreshLabel: 'Refresh camera',
      musicPlay: 'Play background music',
      musicPause: 'Pause background music',
      durH: (h, m) => `${h}h ${m}m`,
      durM: (m, s) => `${m}m ${s}s`,
      durS: (s) => `${s}s`,
      historyTitle: "Today's Feed History (PetKit)",
      historyNote: "Every dispense the device itself detected — site, app, physical button, or scheduled auto-feed. PetKit's cloud sync lags a few minutes, so a fresh feed may not show immediately",
      historyLoading: 'Loading…',
      historyEmpty: 'No records yet',
      historyError: "Couldn't load history",
      historyRefresh: 'Refresh history',
      infoLabel: 'About Roll Roll',
      infoSubtitle: 'Born Aug 2025 · Hong Kong 🇭🇰',
      infoBio: "Hi, I'm Roll Roll — a curly-eared kitten born in Hong Kong in August 2025. In April 2026 I met my mom and decided to adopt her. I love sleeping, eating, and getting head pats. What you're watching right now is my home — the camera points straight at my food bowl, so come visit me!",
      infoFeedTitle: '🍚 Feed Me',
      infoFeedText: (min) => `Press the "Feed Cat" button and I'll get one portion of kibble. But don't overfeed me: only once every ${min} minutes, open 07:00 - 23:59 (HK time) daily — I need my sleep at night~`,
      infoPhotosTitle: '📷 Photos',
      infoHighlightTitle: "📺 This Episode",
      recordingsRowTitle: 'Feeding Clips',
      recordingsRowSub: 'Watch feeding clips from both cameras',
      recordingsTitle: 'Feeding Clips',
      recordingsSub: '60-second clips from the last 7 days',
      recordingsLoading: 'Loading…',
      recordingsEmpty: 'No clips yet',
      recordingsError: "Couldn't load clips",
      recordingsColTime: 'Time',
      recordingsColCamera: 'Camera',
      recordingsPartialError: (name) => `Could not load ${name} clips`,
      activityTitle: 'Feeding Activity',
      overviewActivityTitle: "Today's Feeding Activity (Upstairs + Downstairs)",
      activityPartialError: (name) => `Couldn't load ${name} activity. Showing the other camera.`,
      activitySystem: 'system',
      activityFedMsg: '🍚 Just fed Roll Roll',
      activityWetFoodMsg: '🥫🐟 Just fed Roll Roll wet food',
      peanutActivityWetFoodMsg: '🥫🐟 Just fed Peanut wet food',
      peanutActivityAutoMsg: (w, min) => `🤖 No one fed Peanut during ${w}, auto-fed a portion. Next feed in ${min} min`,
      activityFedPending: 'clip rendering…',
      activityClipMsg: '📹 Clip ready',
      activityWatch: 'Watch clip',
      activityLoading: 'Loading…',
      activityEmpty: 'No feeds yet',
      activityError: "Couldn't load activity"
    }
  };

  let lang = 'zh';
  $: t = translations[lang];

  function setLang(l) {
    lang = l;
    localStorage.setItem(LANG_KEY, l);
  }

  // first-visit default: honour the visitor's own browser/OS language instead
  // of always forcing 繁中 — any zh* locale (zh-HK/zh-TW/zh-CN…) → Chinese,
  // everything else → English. A manual toggle (stored in localStorage) always
  // wins over this, so it only ever picks the *initial* language.
  function detectLang() {
    const prefs = navigator.languages || [navigator.language || ''];
    return prefs.some((l) => l.toLowerCase().startsWith('zh')) ? 'zh' : 'en';
  }

  let videoRtcEl;
  let overviewRollRtcEl;
  let overviewPeanutRtcEl;
  let overviewSideRtcEl;
  let sideRtcEl;
  let sideCameraConnected = false;
  let overviewConnected = { roll_roll: false, peanut: false };
  let musicEl;
  let musicPlaying = false;
  let musicAutoStartPending = true;
  let musicWasPlayingWhenHidden = false;
  let christmasTheme = isChristmasTheme();
  let themeTimer;

  function refreshChristmasTheme() {
    const next = isChristmasTheme();
    document.documentElement.classList.toggle('christmas-theme', next);
    if (next === christmasTheme) return;
    const resumeMusic = !!musicEl && !musicEl.paused && !document.hidden;
    christmasTheme = next;
    tick().then(() => {
      musicEl?.load();
      if (resumeMusic) playMusic();
    });
  }

  async function playMusic() {
    if (!musicEl) return;
    try {
      await musicEl.play();
      musicAutoStartPending = false;
    } catch (error) {
      // Audible autoplay may be blocked until a real visitor interaction.
      musicPlaying = false;
    }
  }

  function startMusicOnFirstInteraction(event) {
    if (!musicAutoStartPending || !musicEl?.paused || event.target?.closest?.('.music-control')) return;
    // Run play() inside the trusted click handler, before any async work.
    playMusic();
  }

  function toggleMusic() {
    if (!musicEl) return;
    if (musicEl.paused) playMusic();
    else {
      musicAutoStartPending = false;
      musicEl.pause();
    }
  }

  function handleMusicVisibilityChange() {
    if (!musicEl) return;
    if (document.hidden) {
      musicWasPlayingWhenHidden = !musicEl.paused;
      musicEl.pause();
    } else if (musicWasPlayingWhenHidden) {
      musicWasPlayingWhenHidden = false;
      // If the browser blocks resuming, the next real tap can try again.
      musicAutoStartPending = true;
      playMusic();
    }
  }

  class CatCamVideo extends VideoRTC {
    constructor() {
      super();
      // Must be set before oninit() ever runs (i.e. before the element
      // upgrades), since oninit() only reads this once to decide whether to
      // register the visibilitychange listener at all — setting it later as
      // a property has no effect, the listener is already attached. Without
      // this, iOS backgrounding the tab (screenshot, lock, app switch) trips
      // the listener and the component closes its own WebSocket 5s later.
      this.visibilityCheck = false;
    }

    oninit() {
      super.oninit();
      // keep the native controls (play/pause, mute, fullscreen, PiP via ⋮) —
      // just tag the video so app.css can hide the one bad part, the timeline
      // scrubber: a live MSE stream has no real timeline, so that bar flickers
      // and resets on hover, looking like the stream keeps reloading. oninit
      // fires once on connectedCallback, so the class survives ws reconnects.
      this.video.classList.add('live-cam');
    }
  }

  let selectedPet = null;
  let status = null;
  let overviewStatus = { roll_roll: null, peanut: null };
  let overviewSecs = { roll_roll: 0, peanut: 0 };
  let overviewFeeding = null;
  let localWetSecs = 0;
  let localWetEndSecs = 0;
  $: displayTitle = `${selectedPet === null ? t.homeTitle : selectedPet === 'peanut' ? t.peanutTitle : t.title}${status?.preview_mode ? '(dev)' : ''}`;
  let feeding = false;
  let localSecs = 0;
  let toast = null;
  let toastTimer;
  let pollTimer;
  let tickTimer;
  let offlineRefreshTick = 0;
  let cameraConnected = false;
  let cameraCheckTimer;
  let showInfoModal = false;
  let lightboxSrc = null;
  let showRecordingsModal = false;
  let recordings = null;
  let recordingsLoading = false;
  let recordingsError = false;
  let recordingsWarning = '';
  let playingClip = null;

  let activity = null;
  let activityLoading = false;
  let activityError = false;
  let activityWarning = '';
  let activityCounts = { roll_roll: null, peanut: null };
  let activityTimer;
  let activityFeedEl;
  let lastActivityCount = 0;

  // chat-style feed: keep the newest line in view at the bottom. only scroll
  // when the number of lines actually changes (a new feed/clip), not on every
  // 15s status re-render — otherwise it'd fight a user scrolling up to read back
  afterUpdate(() => {
    if (activityFeedEl && activityLines.length !== lastActivityCount) {
      activityFeedEl.scrollTop = activityFeedEl.scrollHeight;
      lastActivityCount = activityLines.length;
    }
  });

  let secretTapCount = 0;
  let secretTapTimer;
  let showAdminModal = false;
  let adminPassword = '';
  let adminUnlockError = '';
  let unlockingAdmin = false;
  let adminToken = null;
  let onlineCount = null;
  let overviewAdminRevision = 0;
  let adminFeeding = false;
  let adminTesting = false;
  let wetFoodFeeding = false;
  let wetReservations = [];
  let wetReservationDraft = null;
  let wetReservationError = '';
  let savingWetReservation = false;
  let history = null;
  let historyLoading = false;
  let historyError = false;
  let adminEvents = null;
  let adminEventsLoading = false;
  let adminEventsError = false;
  let adminEventsHasMore = false;
  let eaterDrafts = {};
  let savingEaterId = null;

  const ANNOUNCEMENT_DISMISSED_KEY = 'catcam_announcement_dismissed';
  let showAnnouncement = false;
  let announcementDraft = null;
  let savingAnnouncement = false;
  let cooldownDraft = null;
  let savingCooldown = false;
  let autoFeedDraft = null;
  let autoFeedError = '';
  let savingAutoFeed = false;
  let startingFasting = false;
  let clearingFasting = false;

  async function refresh() {
    const pet = selectedPet;
    try {
      if (pet === null) {
        const [roll, peanut] = await Promise.all([getStatus('roll_roll'), getStatus('peanut')]);
        if (selectedPet !== null) return;
        overviewStatus = { roll_roll: roll, peanut };
        overviewSecs = {
          roll_roll: roll.seconds_until_next ?? 0,
          peanut: peanut.seconds_until_next ?? 0
        };
        status = roll;
        return;
      }
      const result = await getStatus(pet);
      if (pet !== selectedPet) return;
      status = result;
      localSecs = status.seconds_until_next ?? 0;
      localWetSecs = status.seconds_until_wet_food ?? 0;
      localWetEndSecs = status.seconds_until_wet_food_end ?? 0;
      if (adminToken) loadWetReservations();
    } catch (e) {
      showToast('err', t.connErr);
    }
  }

  async function loadOnlineCount() {
    const token = adminToken;
    if (!token || document.hidden) return;
    try {
      const { httpOk, data } = await adminOnlineCount(token);
      if (token !== adminToken) return;
      if (httpOk && data.ok) onlineCount = data.count;
      else if (data.reason === 'unauthorized') lockAdmin();
      else onlineCount = null;
    } catch {
      if (token === adminToken) onlineCount = null;
    }
  }

  function handlePresenceVisibilityChange() {
    if (document.hidden) return;
    refresh().then(loadOnlineCount);
  }

  function showToast(type, text) {
    toast = { type, text };
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (toast = null), 4000);
  }

  async function onFeed() {
    if (feeding || !status?.can_feed) return;
    const pet = selectedPet;
    feeding = true;
    const { httpOk, data } = await feed(pet);
    feeding = false;
    if (httpOk && data.ok) {
      showToast('ok', data.message || t.fedFallback);
    } else {
      showToast(data.reason === 'outside_hours' ? 'warn' : 'warn',
        data.message || t.cantFeedFallback);
    }
    await refresh();
    await loadActivity();
  }

  async function onOverviewFeed(pet) {
    if (feeding || !overviewStatus[pet]?.can_feed) return;
    feeding = true;
    overviewFeeding = pet;
    try {
      const { httpOk, data } = await feed(pet);
      if (httpOk && data.ok) {
        overviewStatus = { ...overviewStatus, [pet]: { ...overviewStatus[pet], ...data } };
        overviewSecs = { ...overviewSecs, [pet]: data.seconds_until_next ?? 0 };
        showToast('ok', data.message || t.fedFallback);
      } else {
        showToast('warn', data.message || t.cantFeedFallback);
      }
      await refresh();
      await loadActivity();
    } catch (e) {
      showToast('err', t.connErr);
    } finally {
      feeding = false;
      overviewFeeding = null;
    }
  }

  function overviewFeedLabel(pet, tr, seconds, st, pendingPet) {
    const name = tr.feedBtnReady;
    if (!st) return tr.activityLoading;
    if (pendingPet === pet) return tr.feedBtnFeeding;
    if (st.can_feed) return name;
    if (st.cats_away) return tr.awayTitle;
    if (st.reason === 'fasting') return pet === 'peanut' ? tr.peanutFastingBtn : tr.fastingBtn;
    if (st.reason === 'wet_food_reserved') return pet === 'peanut' ? tr.peanutWetReservationBlocked : tr.wetReservationBlocked;
    if (st.reason === 'ha_offline') return tr.feederOffline;
    if (st.reason === 'stream_offline') return tr.streamOffline;
    return `${name} ${fmt(seconds, tr)}`.trim();
  }

  async function switchPet(pet) {
    if (pet === selectedPet || feeding) return;
    // VideoRTC keeps its active WebSocket when `src` changes. Stop the old
    // connection before Svelte replaces the player for the other camera.
    videoRtcEl?.ondisconnect?.();
    sideRtcEl?.ondisconnect?.();
    overviewSideRtcEl?.ondisconnect?.();
    selectedPet = pet;
    status = null;
    activity = null;
    activityCounts = { roll_roll: null, peanut: null };
    activityWarning = '';
    activityError = false;
    lastActivityCount = -1;
    recordings = null;
    autoFeedDraft = null;
    wetReservationDraft = null;
    wetReservations = [];
    history = null;
    cameraConnected = false;
    sideCameraConnected = false;
    await tick();
    initCamera();
    refresh();
    loadActivity();
    if (adminToken && pet !== null) {
      loadAdminEvents(true);
      loadHistory();
      loadWetReservations();
    }
  }

  // tr is passed explicitly (not read from the closed-over `t`) so Svelte's
  // template dependency tracking — which only sees the literal arguments at
  // the call site, not what the function reads internally — re-runs this
  // when the language toggles, not just when localSecs ticks.
  function fmt(secs, tr) {
    if (secs <= 0) return '';
    const h = Math.floor(secs / 3600);
    const m = Math.floor((secs % 3600) / 60);
    const s = secs % 60;
    if (h > 0) return tr.durH(h, m);
    if (m > 0) return tr.durM(m, String(s).padStart(2, '0'));
    return tr.durS(s);
  }

  function onLogoClick() {
    secretTapCount += 1;
    clearTimeout(secretTapTimer);
    secretTapTimer = setTimeout(() => (secretTapCount = 0), 1500);
    if (secretTapCount >= 5) {
      secretTapCount = 0;
      adminPassword = '';
      adminUnlockError = '';
      showAdminModal = true;
    }
  }

  function openInfoModal() {
    showInfoModal = true;
  }

  function closeInfoModal() {
    showInfoModal = false;
  }

  function openRecordingsModal() {
    showRecordingsModal = true;
    loadRecordings();
  }

  function closeRecordingsModal() {
    showRecordingsModal = false;
  }

  async function loadRecordings() {
    recordingsLoading = true;
    recordingsError = false;
    recordingsWarning = '';
    const pets = ['roll_roll', 'peanut'];
    const results = await Promise.allSettled(pets.map((pet) => getRecordings(pet)));
    recordings = results.flatMap((result, index) => result.status === 'fulfilled'
      ? (result.value.recordings || []).map((recording) => ({ ...recording, pet_id: pets[index] }))
      : []);
    recordings.sort((a, b) => b.recorded_at.localeCompare(a.recorded_at));
    const failed = results.flatMap((result, index) => result.status === 'rejected' ? [pets[index]] : []);
    recordingsError = failed.length === pets.length;
    if (failed.length && !recordingsError) {
      const name = failed[0] === 'peanut' ? t.cameraUpstairs : t.cameraDownstairs;
      recordingsWarning = t.recordingsPartialError(name);
    }
    recordingsLoading = false;
  }

  function countActualEaters(events) {
    const counts = { roll_roll: 0, peanut: 0 };
    for (const event of events) {
      for (const eater of event.eaters || []) {
        if (eater === 'roll_roll' || eater === 'peanut') counts[eater] += 1;
      }
    }
    return counts;
  }

  // every real dispense (site/app/physical/auto) lands one feed_event, with
  // its clip filled in ~1 min later once the recording renders. an owner wet-
  // food meal is inserted directly with source=admin_wet_food and deliberately
  // has no clip. activityLoading only gates the very first load; later polls
  // refresh in place without flashing over an already-populated feed
  async function loadActivity() {
    const pet = selectedPet;
    if (activity === null) activityLoading = true;
    const results = await Promise.allSettled([getActivity('roll_roll'), getActivity('peanut')]);
    if (pet !== selectedPet) return;
    const failed = results.map((result, index) => result.status === 'rejected' ? index : -1).filter((index) => index !== -1);
    activityCounts = failed.length === 0
      ? countActualEaters(results.flatMap((result) => result.value.events || []))
      : { roll_roll: null, peanut: null };
    if (pet === null) {
      activity = results.flatMap((result) => result.status === 'fulfilled' ? (result.value.events || []) : []);
      activityError = failed.length === 2;
      activityWarning = failed.length === 1 ? t.activityPartialError(failed[0] === 0 ? t.cameraDownstairs : t.cameraUpstairs) : '';
      activityLoading = false;
      return;
    }
    const selectedResult = results[pet === 'peanut' ? 1 : 0];
    if (selectedResult.status === 'fulfilled') {
      activity = selectedResult.value.events || [];
      activityError = false;
      activityWarning = '';
    } else {
      activityError = true;
    }
    activityLoading = false;
  }

  // two-phase: each event becomes a "fed" line at fed_at, plus — once its clip
  // exists — a separate "clip ready" line at clip_ready_at. flattened and
  // sorted oldest-first (chat style) so each "餵咗 → 錄影好咗" pair reads top
  // to bottom; the feed auto-scrolls to the newest at the bottom
  $: activityLines = (activity || [])
    .flatMap((e) => {
      // Missing clips also include private, failed and skipped recordings.
      const eaters = e.eaters?.length ? e.eaters : [e.pet_id];
      const lines = [{
        id: e.id,
        kind: 'fed',
        at: e.fed_at,
        pending: !e.clip && e.clip_pending === true,
        source: e.source,
        note: e.note,
        pet_id: e.pet_id,
        eaters,
        eater_basis: e.eater_basis || 'default'
      }];
      if (e.clip) {
        lines.push({ id: e.id, kind: 'clip', at: e.clip_ready_at || e.fed_at, clip: e.clip, pet_id: e.pet_id, eaters });
      }
      return lines;
    })
    .sort((a, b) => (a.at < b.at ? -1 : a.at > b.at ? 1 : 0));

  function formatRecordingTime(iso) {
    const d = new Date(iso);
    const parts = Object.fromEntries(
      new Intl.DateTimeFormat('en-GB', {
        timeZone: 'Asia/Hong_Kong',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false
      })
        .formatToParts(d)
        .map((p) => [p.type, p.value])
    );
    return `${parts.month}-${parts.day} ${parts.hour}:${parts.minute}`;
  }

  function closeAdminModal() {
    showAdminModal = false;
    adminPassword = '';
    adminUnlockError = '';
  }

  async function unlockAdmin() {
    const token = adminPassword.trim();
    if (!token || unlockingAdmin) return;
    unlockingAdmin = true;
    adminUnlockError = '';
    let response;
    try {
      response = await adminFeedEvents(token, 'roll_roll', 0);
    } catch (error) {
      unlockingAdmin = false;
      adminUnlockError = t.connErr;
      return;
    }
    unlockingAdmin = false;
    if (!response.httpOk || !response.data.ok) {
      adminUnlockError = response.data.message || t.wrongPwFallback;
      return;
    }
    adminToken = token;
    localStorage.setItem(ADMIN_TOKEN_KEY, token);
    loadOnlineCount();
    closeAdminModal();
    showToast('ok', t.unlockedToast);
    if (selectedPet === null) await refresh();
    else {
      loadHistory();
      loadWetReservations();
      loadAdminEvents(true);
    }
  }

  function lockAdmin() {
    adminToken = null;
    onlineCount = null;
    localStorage.removeItem(ADMIN_TOKEN_KEY);
    showToast('ok', t.lockedToast);
    history = null;
    adminEvents = null;
    eaterDrafts = {};
    announcementDraft = null;
    cooldownDraft = null;
    autoFeedDraft = null;
    autoFeedError = '';
    wetReservations = [];
    wetReservationDraft = null;
  }

  function formatPetkitTime(ts) {
    // PetKit's history API returns naive HK-local timestamps (no offset);
    // only today's events are shown, so just the time is enough
    if (!ts) return '';
    const d = new Date(ts + '+08:00');
    return d.toLocaleString('zh-HK', {
      timeZone: 'Asia/Hong_Kong',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false
    });
  }

  async function loadHistory() {
    if (!adminToken) return;
    historyLoading = true;
    historyError = false;
    const { httpOk, data } = await adminHistory(adminToken, selectedPet ?? 'roll_roll');
    historyLoading = false;
    if (httpOk && data.ok) {
      history = data.petkit_log || [];
    } else {
      historyError = true;
      if (data.reason === 'unauthorized') lockAdmin();
    }
  }

  const eaterPets = ['roll_roll', 'peanut'];
  function eaterNames(ids, labels = t) {
    return (ids || []).map((id) => id === 'peanut' ? labels.petPeanut : id === 'roll_roll' ? labels.petRoll : id).join('＋');
  }
  function sameEaters(a, b) {
    return JSON.stringify([...(a || [])].sort()) === JSON.stringify([...(b || [])].sort());
  }
  function setEater(event, id, checked) {
    const current = eaterDrafts[event.id] || event.eaters;
    // An empty draft is valid while switching cats, but cannot be saved.
    const next = checked ? [...new Set([...current, id])] : current.filter((eater) => eater !== id);
    eaterDrafts = { ...eaterDrafts, [event.id]: next };
  }

  let adminEventsRequest = 0;
  async function loadAdminEvents(reset = true) {
    if (!adminToken || selectedPet === null || (!reset && (adminEventsLoading || !adminEventsHasMore))) return;
    const requestId = ++adminEventsRequest;
    const pet = selectedPet;
    const token = adminToken;
    const offset = reset ? 0 : (adminEvents?.length || 0);
    if (reset) {
      adminEvents = null;
      eaterDrafts = {};
    }
    adminEventsLoading = true;
    adminEventsError = false;
    let response;
    try {
      response = await adminFeedEvents(token, pet, offset);
    } catch (error) {
      if (requestId === adminEventsRequest) {
        adminEventsLoading = false;
        adminEventsError = true;
      }
      return;
    }
    const { httpOk, data } = response;
    if (requestId !== adminEventsRequest || pet !== selectedPet || token !== adminToken) return;
    adminEventsLoading = false;
    if (httpOk && data.ok) {
      adminEvents = reset ? data.events : [...(adminEvents || []), ...data.events];
      adminEventsHasMore = data.has_more;
      eaterDrafts = Object.fromEntries(adminEvents.map((event) => [event.id, [...event.eaters]]));
    } else {
      adminEventsError = true;
      if (data.reason === 'unauthorized') lockAdmin();
    }
  }

  async function saveEventEaters(event, restore = false) {
    const ids = restore ? [event.pet_id] : eaterDrafts[event.id];
    if (!adminToken || savingEaterId !== null || (!restore && (!ids?.length || sameEaters(ids, event.eaters)))) return;
    savingEaterId = event.id;
    let response;
    try {
      response = await adminSetFeedEventEaters(adminToken, event.id, ids, restore);
    } catch (error) {
      savingEaterId = null;
      showToast('err', t.eaterSaveFailed);
      return;
    }
    const { httpOk, data } = response;
    savingEaterId = null;
    if (httpOk && data.ok) {
      adminEvents = adminEvents.map((item) => item.id === event.id ? data.event : item);
      eaterDrafts = { ...eaterDrafts, [event.id]: [...data.event.eaters] };
      showToast('ok', t.eaterSaved);
      await loadActivity();
    } else {
      showToast('err', data.message || t.eaterSaveFailed);
      if (data.reason === 'unauthorized') lockAdmin();
    }
  }

  async function onAdminFeed() {
    if (adminFeeding || !adminToken) return;
    adminFeeding = true;
    const { httpOk, data } = await adminFeed(adminToken, selectedPet);
    adminFeeding = false;
    if (httpOk && data.ok) {
      showToast(data.reservation_cancelled ? 'warn' : 'ok',
        data.reservation_cancelled ? t.wetReservationCancelledByFeed : data.message || t.adminFedFallback);
    } else {
      showToast('err', data.message || t.wrongPwFallback);
      if (data.reason === 'unauthorized') {
        lockAdmin();
      }
    }
    await refresh();
    if (adminToken) loadHistory();
    if (adminToken) loadWetReservations();
  }

  async function onAdminFeedTest() {
    if (adminTesting || !adminToken) return;
    adminTesting = true;
    const { httpOk, data } = await adminFeedTest(adminToken, selectedPet);
    adminTesting = false;
    if (httpOk && data.ok) {
      showToast(data.reservation_cancelled ? 'warn' : 'ok',
        data.reservation_cancelled ? t.wetReservationCancelledByFeed : data.message || t.adminTestFallback);
    } else {
      showToast('err', data.message || t.wrongPwFallback);
      if (data.reason === 'unauthorized') {
        lockAdmin();
      }
    }
    await refresh();
    if (adminToken) loadHistory();
    if (adminToken) loadWetReservations();
  }

  async function onWetFood() {
    if (wetFoodFeeding || !adminToken) return;
    wetFoodFeeding = true;
    const { httpOk, data } = await adminWetFood(adminToken, selectedPet);
    wetFoodFeeding = false;
    if (httpOk && data.ok) {
      showToast('ok', data.message || t.wetFoodFallback);
      // The backend inserts feed_event synchronously, so refresh the public
      // activity immediately instead of waiting for its 30-second poll.
      await loadActivity();
    } else {
      showToast('err', data.message || t.wrongPwFallback);
      if (data.reason === 'unauthorized') {
        lockAdmin();
      }
    }
    await refresh();
    if (adminToken) loadWetReservations();
  }

  // pops up once per distinct announcement text — dismissing stores that
  // exact text, so only a genuinely new/changed announcement re-opens it
  $: if (status?.announcement && status.announcement !== localStorage.getItem(ANNOUNCEMENT_DISMISSED_KEY)) {
    showAnnouncement = true;
  }

  function dismissAnnouncement() {
    localStorage.setItem(ANNOUNCEMENT_DISMISSED_KEY, status.announcement);
    showAnnouncement = false;
  }

  function openAnnouncement() {
    if (status?.announcement) showAnnouncement = true;
  }

  // one-time prefill when the admin panel first has both a token and a
  // loaded status — not a plain assignment on every status poll, which
  // would wipe out whatever the admin is mid-typing every 15s
  $: if (adminToken && status && announcementDraft === null) {
    announcementDraft = status.announcement ?? '';
  }

  const DIGITS = Array.from({ length: 10 }, (_, i) => String(i));

  function cooldownDigits(value) {
    const bounded = Math.max(120, Math.min(240, Number(value) || 120));
    const text = String(Math.trunc(bounded)).padStart(3, '0');
    return { hundreds: text[0], tens: text[1], ones: text[2] };
  }

  function cooldownDraftValue() {
    if (!cooldownDraft) return 120;
    return Number(`${cooldownDraft.hundreds}${cooldownDraft.tens}${cooldownDraft.ones}`);
  }

  function normaliseCooldownDraft() {
    cooldownDraft = cooldownDigits(cooldownDraftValue());
  }

  $: cooldownTensOptions = cooldownDraft?.hundreds === '2'
    ? ['0', '1', '2', '3', '4']
    : ['2', '3', '4', '5', '6', '7', '8', '9'];
  $: cooldownOnesOptions = cooldownDraft?.hundreds === '2' && cooldownDraft?.tens === '4'
    ? ['0']
    : DIGITS;

  $: if (adminToken && status && cooldownDraft === null) {
    cooldownDraft = cooldownDigits(status.cooldown_minutes);
  }

  function autoFeedRows(windows) {
    return (windows ?? []).map((window) => {
      const [start = '', end = ''] = window.split('-');
      return { start, end };
    });
  }

  // one-time prefill of the auto-feed time pickers (same guard as above)
  $: if (adminToken && status && autoFeedDraft === null) {
    autoFeedDraft = autoFeedRows(status.auto_feed_windows);
  }

  $: if (adminToken && status && wetReservationDraft === null) {
    wetReservationDraft = { date: status.server_time.slice(0, 10), start: '18:30', end: '19:30' };
  }

  async function loadWetReservations() {
    if (!adminToken) return;
    const { httpOk, data } = await adminGetWetReservation(adminToken, selectedPet ?? 'roll_roll');
    if (httpOk && data.ok) wetReservations = data.reservations ?? [];
  }

  async function onSaveWetReservation() {
    if (savingWetReservation || !adminToken || !wetReservationDraft) return;
    wetReservationError = '';
    savingWetReservation = true;
    const { httpOk, data } = await adminSaveWetReservation(
      adminToken, wetReservationDraft.date, wetReservationDraft.start, wetReservationDraft.end, selectedPet
    );
    savingWetReservation = false;
    if (httpOk && data.ok) {
      showToast('ok', t.wetReservationSaved);
      await loadWetReservations();
    } else {
      wetReservationError = data.message || 'Could not save reservation';
      if (data.reason === 'unauthorized') lockAdmin();
    }
    await refresh();
  }

  async function onCancelWetReservation(date) {
    if (!adminToken) return;
    const { httpOk, data } = await adminCancelWetReservation(adminToken, date, selectedPet);
    if (httpOk && data.ok) {
      showToast('ok', t.wetReservationCancelled);
      await loadWetReservations();
    } else {
      wetReservationError = data.message || 'Could not cancel reservation';
      if (data.reason === 'unauthorized') lockAdmin();
    }
    await refresh();
  }

  async function onSaveAnnouncement() {
    if (savingAnnouncement || !adminToken) return;
    savingAnnouncement = true;
    const { httpOk, data } = await adminSetAnnouncement(adminToken, announcementDraft ?? '');
    savingAnnouncement = false;
    if (httpOk && data.ok) {
      showToast('ok', t.announcementSaved);
    } else {
      showToast('err', data.message || t.announcementSaveFail);
      if (data.reason === 'unauthorized') {
        lockAdmin();
      }
    }
    await refresh();
  }

  async function onSaveCooldown() {
    if (savingCooldown || !adminToken || !cooldownDraft) return;
    normaliseCooldownDraft();
    const value = cooldownDraftValue();
    savingCooldown = true;
    const { httpOk, data } = await adminSetCooldown(adminToken, value);
    savingCooldown = false;
    if (httpOk && data.ok) {
      cooldownDraft = cooldownDigits(data.cooldown_minutes);
      showToast(data.reservation_cancelled ? 'warn' : 'ok',
        data.reservation_cancelled ? t.wetReservationCancelledByCooldown : t.cooldownSaved(data.cooldown_minutes));
      if (data.reservation_cancelled) loadWetReservations();
      if (selectedPet === null) overviewAdminRevision += 1;
    } else {
      showToast('err', data.message || t.cooldownSaveFail);
      if (data.reason === 'unauthorized') {
        lockAdmin();
      }
    }
    await refresh();
  }

  async function onSaveAutoFeed() {
    if (savingAutoFeed || !adminToken) return;
    autoFeedError = '';
    const windows = [];
    for (const row of autoFeedDraft ?? []) {
      if (!row.start || !row.end || row.start >= row.end || row.end > '22:59') {
        autoFeedError = t.autoFeedInvalid;
        return;
      }
      const window = `${row.start}-${row.end}`;
      if (windows.includes(window)) {
        autoFeedError = t.autoFeedDuplicate;
        return;
      }
      windows.push(window);
    }
    savingAutoFeed = true;
    const { httpOk, data } = await adminSetAutoFeed(adminToken, windows, selectedPet);
    savingAutoFeed = false;
    if (httpOk && data.ok) {
      // reflect the server's validated/normalised list back into the pickers
      autoFeedDraft = autoFeedRows(data.auto_feed_windows);
      const deferred = data.starts_tomorrow ?? [];
      showToast('ok', deferred.length ? t.autoFeedStartsTomorrow(deferred) : t.autoFeedSaved);
    } else {
      autoFeedError = data.message || t.autoFeedSaveFail;
      showToast('err', autoFeedError);
      if (data.reason === 'unauthorized') {
        lockAdmin();
      }
    }
    await refresh();
  }

  function addAutoFeedWindow() {
    if ((autoFeedDraft?.length ?? 0) >= 10) {
      autoFeedError = t.autoFeedLimit;
      return;
    }
    autoFeedDraft = [...(autoFeedDraft ?? []), { start: '07:00', end: '07:30' }];
    autoFeedError = '';
  }

  function removeAutoFeedWindow(index) {
    autoFeedDraft = (autoFeedDraft ?? []).filter((_, i) => i !== index);
    autoFeedError = '';
  }

  async function onStartFasting() {
    if (startingFasting || !adminToken) return;
    startingFasting = true;
    const { httpOk, data } = await adminSetFasting(adminToken, '', selectedPet);
    startingFasting = false;
    if (httpOk && data.ok) {
      showToast('ok', t.fastingStarted);
    } else {
      showToast('err', data.message || t.fastingStartFail);
      if (data.reason === 'unauthorized') {
        lockAdmin();
      }
    }
    await refresh();
  }

  async function onClearFasting() {
    if (clearingFasting || !adminToken) return;
    clearingFasting = true;
    const { httpOk, data } = await adminClearFasting(adminToken, selectedPet);
    clearingFasting = false;
    if (httpOk && data.ok) {
      showToast('ok', t.fastingCleared);
    } else {
      showToast('err', data.message || t.fastingClearFail);
      if (data.reason === 'unauthorized') {
        lockAdmin();
      }
    }
    await refresh();
  }

  $: canFeed = status?.can_feed;
  $: btnLabel = feeding
    ? t.feedBtnFeeding
    : canFeed
      ? t.feedBtnReady
      : status?.cats_away ? t.awayTitle
      : status?.reason === 'fasting'
        ? selectedPet === 'peanut' ? t.peanutFastingBtn : t.fastingBtn
        : status?.reason === 'wet_food_reserved'
          ? status.wet_food_in_window
            ? `${selectedPet === 'peanut' ? t.peanutWetReservationInWindow : t.wetReservationInWindow} ${fmt(localWetEndSecs, t)}`.trim()
            : `${selectedPet === 'peanut' ? t.peanutWetReservationBlocked : t.wetReservationBlocked} ${fmt(localWetSecs, t)}`.trim()
        : status?.reason === 'ha_offline'
          ? t.feederOffline
          : status?.reason === 'stream_offline'
            ? t.streamOffline
            : `${t.feedBtnReady} ${fmt(localSecs, t)}`.trim();

  let privacy = null;
  let privacyTimer, privacyBusy = false, privacyRequest = 0;

  async function syncPrivacy() {
    const id = ++privacyRequest;
    try {
      const next = await cameraPrivacy();
      if (id !== privacyRequest || (next.revision === privacy?.revision && next.liveRevision === privacy?.liveRevision)) return;
      if (!Number.isInteger(next.revision) || ['peanut','sidecam','roll_roll'].some(k => typeof next[k] !== 'boolean')) throw Error();
      privacy = next;
      await tick();
      initCamera();
      refresh();
    } catch {
      if (id === privacyRequest) privacy = null;
    }
  }

  async function changePrivacy(key, close, name) {
    if (!privacy || privacyBusy) return;
    if (!close && !confirm(lang === 'zh' ? '解除手動私隱？如無其他保護，鏡頭將公開直播。' + name : 'Remove manual privacy? Video will resume unless another lock applies. ' + name)) return;
    privacyBusy = true;
    try {
      const {httpOk, data} = await setCameraPrivacy(adminToken,key,close,privacy.revision);
      if (!httpOk || !data.ok) throw Error();
      await syncPrivacy();
      if (!privacy || privacy.revision !== data.revision) throw Error();
      showToast('ok', name + (close ? (lang === 'zh' ? ' 已開啟私隱模式' : ' hidden') : (lang === 'zh' ? ' 已解除手動私隱' : ' manual lock removed')));
    } catch {
      showToast('err', lang === 'zh' ? '未能確認私隱狀態，請重新檢查' : 'Privacy unconfirmed. Check again.');
      await syncPrivacy();
    } finally { privacyBusy = false; }
  }

  function configureCamera(el, src) {
    if (!el) return;
    if (!customElements.get('video-rtc')) {
      customElements.define('video-rtc', CatCamVideo);
    }
    // webrtc/mjpeg dropped: webrtc media can't cross the Cloudflare Tunnel
    // (HTTP-only), and go2rtc's HLS here is a fixed 2-segment window that
    // can't absorb tunnel latency. mse (WebSocket) is what actually works.
    el.mode = 'mse';
    // iOS Safari's ManagedMediaSource stays suspended (black frame, no error)
    // unless the video element has autoplay+muted — go2rtc's component doesn't
    // set these itself. Apple's own MMS reference code sets both explicitly.
    if (el.video) {
      el.video.autoplay = true;
      el.video.muted = true;
    }
    // petkit_h264, not petkit: go2rtc's raw WHEP pull declares a codec that
    // doesn't match the real bitstream (SDP says Baseline L3.1, actual is
    // High L5.1) — desktop ignores the mismatch, iOS Safari's MSE doesn't.
    // petkit_h264 is a clean ffmpeg re-encode, self-consistent, iOS-safe.
    el.src = src;
    if (el.ws && !el.ws.privacyChecked) {
      el.ws.privacyChecked = true;
      el.ws.addEventListener('close', () => { if (el.isConnected) syncPrivacy(); });
    }
  }

  function initCamera() {
    if (selectedPet === null) {
      configureCamera(overviewRollRtcEl, '/camera/ws?src=petkit_h264');
      configureCamera(overviewPeanutRtcEl, '/camera-peanut/ws?src=peanut_h264');
      configureCamera(overviewSideRtcEl, '/camera-side/ws?src=sidecam');
    } else {
      configureCamera(videoRtcEl, selectedPet === 'peanut'
        ? '/camera-peanut/ws?src=peanut_h264'
        : '/camera/ws?src=petkit_h264');
      if (selectedPet === 'peanut') configureCamera(sideRtcEl, '/camera-side/ws?src=sidecam');
    }
  }

  function refreshCamera() {
    videoRtcEl?.ondisconnect?.();
    sideRtcEl?.ondisconnect?.();
    initCamera();
  }

  function checkCameraConnection() {
    cameraConnected = videoRtcEl?.wsState === WebSocket.OPEN;
    sideCameraConnected = (selectedPet === null ? overviewSideRtcEl : sideRtcEl)?.wsState === WebSocket.OPEN;
    if (selectedPet === null) {
      overviewConnected = {
        roll_roll: overviewRollRtcEl?.wsState === WebSocket.OPEN,
        peanut: overviewPeanutRtcEl?.wsState === WebSocket.OPEN
      };
    }
  }

  onMount(() => {
    refreshChristmasTheme();
    themeTimer = setInterval(refreshChristmasTheme, 30000);
    document.addEventListener('visibilitychange', refreshChristmasTheme);
    document.addEventListener('visibilitychange', handlePresenceVisibilityChange);
    if (new URLSearchParams(window.location.search).get('pet') === 'peanut') {
      selectedPet = 'peanut';
    }
    playMusic();
    document.addEventListener('click', startMusicOnFirstInteraction, true);
    document.addEventListener('visibilitychange', handleMusicVisibilityChange);
    lang = localStorage.getItem(LANG_KEY) || detectLang();
    adminToken = localStorage.getItem(ADMIN_TOKEN_KEY);
    if (adminToken && selectedPet !== null) loadHistory();
    if (adminToken && selectedPet !== null) loadWetReservations();
    refresh().then(() => { if (adminToken) loadOnlineCount(); });
    loadActivity();
    if (adminToken && selectedPet !== null) loadAdminEvents(true);
    pollTimer = setInterval(() => { refresh(); loadOnlineCount(); }, 15000);
    // a fresh clip only lands ~1 min after a feed (post-roll + ffmpeg), so a
    // slower 30s cadence is plenty and keeps /recordings cheap
    activityTimer = setInterval(loadActivity, 30000);
    tickTimer = setInterval(() => {
      if (localSecs > 0) localSecs -= 1;
      else if (selectedPet !== null && status && !status.can_feed) refresh();
      if (selectedPet === null) {
        overviewSecs = {
          roll_roll: Math.max(0, overviewSecs.roll_roll - 1),
          peanut: Math.max(0, overviewSecs.peanut - 1)
        };
      }
      if (localWetSecs > 0) localWetSecs -= 1;
      if (localWetEndSecs > 0) localWetEndSecs -= 1;
      // while the feeder/stream is offline, poll faster than the 15s main
      // cycle so the button snaps back the moment it recovers (e.g. right
      // after stream auto-recovery) instead of lingering on "直播中斷"
      if (status && (status.reason === 'stream_offline' || status.reason === 'ha_offline')) {
        if (++offlineRefreshTick >= 4) { offlineRefreshTick = 0; refresh(); }
      } else {
        offlineRefreshTick = 0;
      }
    }, 1000);
    syncPrivacy();
    privacyTimer = setInterval(syncPrivacy, 6000);
    document.addEventListener('visibilitychange', syncPrivacy);
    cameraCheckTimer = setInterval(checkCameraConnection, 3000);
  });

  onDestroy(() => {
    document.documentElement.classList.remove('christmas-theme');
    document.removeEventListener('visibilitychange', refreshChristmasTheme);
    document.removeEventListener('visibilitychange', handlePresenceVisibilityChange);
    clearInterval(privacyTimer);
    document.removeEventListener('visibilitychange', syncPrivacy);
    clearInterval(themeTimer);
    document.removeEventListener('click', startMusicOnFirstInteraction, true);
    document.removeEventListener('visibilitychange', handleMusicVisibilityChange);
    musicEl?.pause();
    clearInterval(pollTimer);
    clearInterval(tickTimer);
    clearInterval(cameraCheckTimer);
    clearInterval(activityTimer);
    clearTimeout(toastTimer);
    clearTimeout(secretTapTimer);
    videoRtcEl?.disconnectedCallback?.();
    overviewRollRtcEl?.disconnectedCallback?.();
    overviewPeanutRtcEl?.disconnectedCallback?.();
    overviewSideRtcEl?.disconnectedCallback?.();
    sideRtcEl?.disconnectedCallback?.();
  });
</script>

<svelte:head>
  <title>{displayTitle}</title>
</svelte:head>

<main>
  {#if christmasTheme && privacy && !privacy.peanut && !privacy.roll_roll && !privacy.sidecam}<Snowfall />{/if}
  <audio
    bind:this={musicEl}
    src={christmasTheme ? '/music/city-winter-10-percent.mp3' : '/music/warm-memory-10-percent.mp3'}
    loop
    preload="auto"
    on:play={() => (musicPlaying = true)}
    on:pause={() => (musicPlaying = false)}
    on:error={() => (musicPlaying = false)}
  ></audio>
  {#if status?.preview_mode}
    <div class="preview-banner" role="status">{t.previewBanner}</div>
  {/if}
  <header class:overview-header={selectedPet === null}>
    <div class="header-top">
      <div class="brand">
        <!-- svelte-ignore a11y-click-events-have-key-events -->
        <!-- svelte-ignore a11y-no-static-element-interactions -->
        <span class="logo" on:click={onLogoClick}>🐱</span>
        <div class="brand-title">
          <h1>{displayTitle}</h1>
          <button class="info-btn" on:click={openInfoModal} aria-label={t.infoLabel}>ⓘ</button>
        </div>
      </div>
      {#if selectedPet === null}
        <button class="music-control header-music-control" type="button" on:click={toggleMusic} aria-label={musicPlaying ? t.musicPause : t.musicPlay} title={musicPlaying ? t.musicPause : t.musicPlay} aria-pressed={musicPlaying}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M11 5 6 9H3v6h3l5 4V5Z" />
            {#if musicPlaying}<path d="M15.5 8.5a5 5 0 0 1 0 7" /><path d="M18.5 5.5a9 9 0 0 1 0 13" />{:else}<path d="m16 9 5 6m0-6-5 6" />{/if}
          </svg>
        </button>
      {/if}
    </div>
    <div class="header-right">
      {#if status?.announcement}
        <button class="announcement-btn" on:click={openAnnouncement} aria-label={t.announcementBtnLabel}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M11 6a13 13 0 0 0 8.4-2.8A1 1 0 0 1 21 4v12a1 1 0 0 1-1.6.8A13 13 0 0 0 11 14H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z" />
            <path d="M6 14a12 12 0 0 0 2.4 7.2 2 2 0 0 0 3.2-2.4A8 8 0 0 1 10 14" />
            <path d="M8 6v8" />
          </svg>
        </button>
      {/if}
      <div class="lang-toggle">
        <button class:active={lang === 'zh'} on:click={() => setLang('zh')}>繁中</button>
        <button class:active={lang === 'en'} on:click={() => setLang('en')}>EN</button>
      </div>
      {#if selectedPet !== null}
        <span class="live-badge" class:offline={!cameraConnected}>
          <span class="live-dot"></span>
          {cameraConnected ? t.live : t.liveOffline}
        </span>
      {/if}
    </div>
  </header>

  {#if selectedPet === null}
    <section class="overview" aria-label={t.bothCameras}>
      <div class="overview-grid">
        <div class="overview-item">
          <button class="overview-card" type="button" on:click={() => switchPet('peanut')} aria-label={t.openCamera(t.cameraUpstairs)}>
        {#if privacy?.peanut !== false}
          <PrivacyScreen active={privacy?.peanut} label={t.cameraUpstairs} {lang} />
        {:else}
            <video-rtc class="stage-cam" bind:this={overviewPeanutRtcEl}></video-rtc>
            {#if overviewStatus.peanut?.cats_away}
              <img class="fasting-overlay overview-fasting-overlay" src="/cats-away-overlay.png" alt={t.awayTitle} />
            {:else if overviewStatus.peanut?.fasting}
              <img class="fasting-overlay overview-fasting-overlay" src="/fasting-overlay.jpg" alt={t.peanutFastingBtn} />
            {/if}
            <span class="overview-name" id="overview-upstairs-name">{t.cameraUpstairs}</span>
            <span class="camera-feed-count">{t.cameraFeedCount('peanut', activityCounts.peanut)}</span>
            <span class:offline={!overviewConnected.peanut} class="overview-live">● {overviewConnected.peanut ? t.live : t.liveOffline}</span>
            <span class="sidecam-pip" aria-label={sideCameraConnected ? t.sideCamera : t.sideCameraOffline}>
              {#if privacy?.sidecam}
              <PrivacyScreen active={true} {lang} />
            {:else}
              <video-rtc class="sidecam-video" bind:this={overviewSideRtcEl}></video-rtc>
              {#if !sideCameraConnected}<span class="sidecam-label">{t.liveOffline}</span>{/if}
            {/if}
            </span>
          {/if}
          </button>
          {#if privacy?.peanut === false}
          <button class="overview-feed-btn upstairs-feed" type="button" aria-describedby="overview-upstairs-name" class:ready={overviewStatus.peanut?.can_feed} disabled={feeding || !overviewStatus.peanut?.can_feed} on:click={() => onOverviewFeed('peanut')}>
            {overviewFeedLabel('peanut', t, overviewSecs.peanut, overviewStatus.peanut, overviewFeeding)}
          </button>
        {/if}

        </div>
        <div class="overview-item">
          <button class="overview-card" type="button" on:click={() => switchPet('roll_roll')} aria-label={t.openCamera(t.cameraDownstairs)}>
        {#if privacy?.roll_roll !== false}
          <PrivacyScreen active={privacy?.roll_roll} label={t.cameraDownstairs} {lang} />
        {:else}
            <video-rtc class="stage-cam" bind:this={overviewRollRtcEl}></video-rtc>
            {#if overviewStatus.roll_roll?.cats_away}
              <img class="fasting-overlay overview-fasting-overlay" src="/cats-away-overlay.png" alt={t.awayTitle} />
            {:else if overviewStatus.roll_roll?.fasting}
              <img class="fasting-overlay overview-fasting-overlay" src="/fasting-overlay.jpg" alt={t.fastingBtn} />
            {/if}
            <span class="overview-name" id="overview-downstairs-name">{t.cameraDownstairs}</span>
            <span class="camera-feed-count">{t.cameraFeedCount('roll_roll', activityCounts.roll_roll)}</span>
            <span class:offline={!overviewConnected.roll_roll} class="overview-live">● {overviewConnected.roll_roll ? t.live : t.liveOffline}</span>
          {/if}
          </button>
          {#if privacy?.roll_roll === false}
          <button class="overview-feed-btn" type="button" aria-describedby="overview-downstairs-name" class:ready={overviewStatus.roll_roll?.can_feed} disabled={feeding || !overviewStatus.roll_roll?.can_feed} on:click={() => onOverviewFeed('roll_roll')}>
            {overviewFeedLabel('roll_roll', t, overviewSecs.roll_roll, overviewStatus.roll_roll, overviewFeeding)}
          </button>
        {/if}

        </div>
      </div>
      {#if overviewStatus.roll_roll}
        <p class="hint overview-hint">
          {t.hintLine1(overviewStatus.roll_roll.cooldown_minutes, `${overviewStatus.roll_roll.amount}g`)}
          {t.overviewSleep(overviewStatus.roll_roll.window.close)}
          {t.hintLine3(overviewStatus.roll_roll.window.open, overviewStatus.roll_roll.window.close)}
        </p>
      {/if}
    </section>
    <aside class="activity overview-activity">
      <div class="activity-head">
        <div class="activity-title">{t.overviewActivityTitle}</div>
      </div>
      <div class="activity-feed" bind:this={activityFeedEl}>
        {#if activityWarning}<p class="activity-state">{activityWarning}</p>{/if}
        {#if activityLoading && !activity}
          <p class="activity-state">{t.activityLoading}</p>
        {:else if activityError}
          <p class="activity-state">{t.activityError}</p>
        {:else if activity && activity.length === 0}
          <p class="activity-state">{t.activityEmpty}</p>
        {:else}
          {#each activityLines as line (line.kind + line.id)}
            {#if line.kind === 'clip'}
              <button class="activity-item" on:click={() => (playingClip = line.clip)}>
                <div class="activity-item-head">
                  <span class="activity-time">{formatRecordingTime(line.at)}</span>
                  <span class="activity-camera">{line.pet_id === 'peanut' ? t.cameraUpstairs : t.cameraDownstairs}</span>
                  <span class="activity-eater">{eaterNames(line.eaters, t)}</span>
                  <span class="activity-who">{t.activitySystem}</span>
                </div>
                <div class="activity-item-body">
                  {t.activityClipMsg}，<span class="activity-link">{t.activityWatch} ›</span>
                </div>
              </button>
            {:else}
              <div class="activity-item is-fed">
                <div class="activity-item-head">
                  <span class="activity-time">{formatRecordingTime(line.at)}</span>
                  <span class="activity-camera">{line.pet_id === 'peanut' ? t.cameraUpstairs : t.cameraDownstairs}</span>
                  <span class="activity-eater">{eaterNames(line.eaters, t)}</span>
                  <span class="activity-who">{t.activitySystem}</span>
                </div>
                <div class="activity-item-body">
                  {#if line.eater_basis === 'admin'}
                    {line.source === 'auto' ? '🤖' : line.source === 'admin_wet_food' ? '🥫🐟' : '🍚'}
                    {t.eaterCorrected(eaterNames(line.eaters))}
                  {:else if line.source === 'auto' && line.note}
                    {line.pet_id === 'peanut' ? t.peanutActivityAutoMsg(line.note, status?.cooldown_minutes ?? 120) : t.activityAutoMsg(line.note, status?.cooldown_minutes ?? 120)}
                  {:else if line.source === 'admin_wet_food'}
                    {line.pet_id === 'peanut' ? t.peanutActivityWetFoodMsg : t.activityWetFoodMsg}
                  {:else}
                    {line.pet_id === 'peanut' ? t.peanutActivityFedMsg : t.activityFedMsg}
                  {/if}
                  {#if line.pending}<span class="activity-pending">{t.activityFedPending}</span>{/if}
                </div>
              </div>
            {/if}
          {/each}
        {/if}
      </div>
    </aside>
    {#if adminToken}
      <div class:unavailable={onlineCount === null} class="stat online-stat overview-online" role="status" aria-live="polite">
        <span class:unavailable={onlineCount === null} class="online-dot" aria-hidden="true"></span>
        <span>{t.onlineVisitors} {onlineCount === null ? '—' : onlineCount} {t.onlineUnit}</span>
      </div>
      <PrivacyControls token={adminToken} refresh={syncPrivacy} preview={status?.preview_mode} state={privacy} {lang} busy={privacyBusy} change={changePrivacy} {selectedPet} />
      <div class="overview-admin-grid">
        <OverviewAdminPanel pet="peanut" token={adminToken} status={overviewStatus.peanut} {t} revision={overviewAdminRevision} onRefresh={() => Promise.all([refresh(), loadActivity()])} onToast={showToast} onLock={lockAdmin} />
        <OverviewAdminPanel pet="roll_roll" token={adminToken} status={overviewStatus.roll_roll} {t} revision={overviewAdminRevision} onRefresh={() => Promise.all([refresh(), loadActivity()])} onToast={showToast} onLock={lockAdmin} />
      </div>
      <section class="admin-panel overview-global-admin" aria-label={t.siteSettings}>
        <h2>{t.siteSettings}</h2>
        <div class="overview-global-grid">
          <div class="history">
            <div class="history-head"><div class="history-title">{t.announcementSectionTitle}</div></div>
            <textarea class="announcement-input" placeholder={t.announcementPlaceholder} bind:value={announcementDraft} maxlength="500"></textarea>
            <button class="admin-btn" disabled={savingAnnouncement} on:click={onSaveAnnouncement}>
              {savingAnnouncement ? t.announcementSaving : t.announcementSaveBtn}
            </button>
          </div>
          <div class="history">
            <div class="history-head"><div class="history-title">{t.cooldownSectionTitle}</div></div>
            <p class="history-note" id="overview-cooldown-hint">{t.cooldownHint}</p>
            {#if cooldownDraft}
              <div class="cooldown-picker" aria-describedby="overview-cooldown-hint">
                <label class="cooldown-digit"><span>{t.cooldownHundredsLabel}</span><select bind:value={cooldownDraft.hundreds} on:change={normaliseCooldownDraft}><option value="1">1</option><option value="2">2</option></select></label>
                <label class="cooldown-digit"><span>{t.cooldownTensLabel}</span><select bind:value={cooldownDraft.tens} on:change={normaliseCooldownDraft}>{#each cooldownTensOptions as digit}<option value={digit}>{digit}</option>{/each}</select></label>
                <label class="cooldown-digit"><span>{t.cooldownOnesLabel}</span><select bind:value={cooldownDraft.ones} on:change={normaliseCooldownDraft}>{#each cooldownOnesOptions as digit}<option value={digit}>{digit}</option>{/each}</select></label>
                <span class="cooldown-unit">{t.cooldownMinutesUnit}</span>
              </div>
            {/if}
            <button class="admin-btn" disabled={savingCooldown || !cooldownDraft} on:click={onSaveCooldown}>
              {savingCooldown ? t.cooldownSaving : t.cooldownSaveBtn}
            </button>
          </div>
        </div>
        <button class="admin-lock" on:click={lockAdmin}>{t.adminLockBtn}</button>
      </section>
    {/if}
  {:else}
  <nav class="pet-switch" aria-label="選擇貓咪">
    <button type="button" class="back-to-cameras" on:click={() => switchPet(null)} aria-label={t.backToCameras} title={t.backToCameras}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6" /></svg>
    </button>
    <button type="button" class:active={selectedPet === 'peanut'} on:click={() => switchPet('peanut')}>{t.cameraUpstairs}</button>
    <button type="button" class:active={selectedPet === 'roll_roll'} on:click={() => switchPet('roll_roll')}>{t.cameraDownstairs}</button>
  </nav>

  <div class="live-layout">
    <div class="live-main">
      <section class="stage">
        {#if privacy?.[selectedPet] !== false}
          <PrivacyScreen active={privacy?.[selectedPet]} label={selectedPet === 'peanut' ? t.cameraUpstairs : t.cameraDownstairs} {lang} />
        {:else}
        {#key selectedPet}
          <video-rtc class="stage-cam" bind:this={videoRtcEl}></video-rtc>
        {/key}
        {#if selectedPet === 'peanut'}
          <div class="sidecam-pip" aria-label={sideCameraConnected ? t.sideCamera : t.sideCameraOffline}>
            {#if privacy?.sidecam}
              <PrivacyScreen active={true} {lang} />
            {:else}
              <video-rtc class="sidecam-video" bind:this={sideRtcEl}></video-rtc>
            {#if !sideCameraConnected}<span class="sidecam-label">{t.liveOffline}</span>{/if}
            {/if}
          </div>
        {/if}
        <button class="music-control" type="button" on:click={toggleMusic} aria-label={musicPlaying ? t.musicPause : t.musicPlay} title={musicPlaying ? t.musicPause : t.musicPlay} aria-pressed={musicPlaying}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M11 5 6 9H3v6h3l5 4V5Z" />
            {#if musicPlaying}
              <path d="M15.5 8.5a5 5 0 0 1 0 7" />
              <path d="M18.5 5.5a9 9 0 0 1 0 13" />
            {:else}
              <path d="m16 9 5 6m0-6-5 6" />
            {/if}
          </svg>
        </button>
        <button class="stage-refresh" on:click={refreshCamera} aria-label={t.refreshLabel}>↻</button>
        <span class="camera-feed-count stage-feed-count">{t.cameraFeedCount(selectedPet, activityCounts[selectedPet])}</span>
        <div class="stage-watermark" class:with-sidecam={selectedPet === 'peanut'}>cat.kelvinp.work</div>
        {#if status?.cats_away}
          <img class="fasting-overlay" src="/cats-away-overlay.png" alt={t.awayTitle} />
        {:else if status?.fasting}
          <img class="fasting-overlay" src="/fasting-overlay.jpg" alt={selectedPet === 'peanut' ? t.peanutFastingBtn : t.fastingBtn} />
        {/if}
        <button
          class="stage-feed-btn" class:upstairs-feed={selectedPet === 'peanut'}
          class:ready={canFeed}
          disabled={!canFeed || feeding}
          on:click={onFeed}
        >
          {btnLabel}
        </button>

        {/if}
      </section>

      <section class="action">
        <p class="hint">
          {t.hintLine1(status?.cooldown_minutes ?? 120, selectedPet === 'peanut' ? t.peanutAmount(status?.amount ?? 1) : `${status?.amount ?? 10}g`)}
          {t.hintLine2(status?.window?.close ?? '23:59', selectedPet === 'peanut' ? t.petPeanut : t.petRoll)}
          {t.hintLine3(status?.window?.open ?? '07:00', status?.window?.close ?? '23:59')}
        </p>
      </section>
    </div>

    <aside class="activity">
      <div class="activity-head">
        <div class="activity-title">{t.activityTitle}</div>
      </div>
      <div class="activity-feed" bind:this={activityFeedEl}>
        {#if activityLoading && !activity}
          <p class="activity-state">{t.activityLoading}</p>
        {:else if activityError}
          <p class="activity-state">{t.activityError}</p>
        {:else if activity && activity.length === 0}
          <p class="activity-state">{t.activityEmpty}</p>
        {:else}
          {#each activityLines as line (line.kind + line.id)}
            {#if line.kind === 'clip'}
              <button class="activity-item" on:click={() => (playingClip = line.clip)}>
                <div class="activity-item-head">
                  <span class="activity-time">{formatRecordingTime(line.at)}</span>
                  <span class="activity-eater">{eaterNames(line.eaters, t)}</span>
                  <span class="activity-who">{t.activitySystem}</span>
                </div>
                <div class="activity-item-body">
                  {t.activityClipMsg}，<span class="activity-link">{t.activityWatch} ›</span>
                </div>
              </button>
            {:else}
              <div class="activity-item is-fed">
                <div class="activity-item-head">
                  <span class="activity-time">{formatRecordingTime(line.at)}</span>
                  <span class="activity-eater">{eaterNames(line.eaters, t)}</span>
                  <span class="activity-who">{t.activitySystem}</span>
                </div>
                <div class="activity-item-body">
                  {#if line.eater_basis === 'admin'}
                    {line.source === 'auto' ? '🤖' : line.source === 'admin_wet_food' ? '🥫🐟' : '🍚'}
                    {t.eaterCorrected(eaterNames(line.eaters))}
                  {:else if line.source === 'auto' && line.note}
                    {selectedPet === 'peanut' ? t.peanutActivityAutoMsg(line.note, status?.cooldown_minutes ?? 120) : t.activityAutoMsg(line.note, status?.cooldown_minutes ?? 120)}
                  {:else if line.source === 'admin_wet_food'}
                    {selectedPet === 'peanut' ? t.peanutActivityWetFoodMsg : t.activityWetFoodMsg}
                  {:else}
                    {selectedPet === 'peanut' ? t.peanutActivityFedMsg : t.activityFedMsg}
                  {/if}
                  {#if line.pending}<span class="activity-pending">{t.activityFedPending}</span>{/if}
                </div>
              </div>
            {/if}
          {/each}
        {/if}
      </div>
    </aside>
  </div>
  {/if}

  {#if adminToken && selectedPet !== null}
    <section class="admin-panel">
      <PrivacyControls token={adminToken} refresh={syncPrivacy} preview={status?.preview_mode} state={privacy} {lang} busy={privacyBusy} change={changePrivacy} {selectedPet} />
      <h2>{selectedPet === 'peanut' ? t.cameraUpstairs : t.cameraDownstairs} · Admin</h2>
      <div class="admin-stats">
        <div class:unavailable={onlineCount === null} class="stat online-stat" role="status" aria-live="polite">
          <span class:unavailable={onlineCount === null} class="online-dot" aria-hidden="true"></span>
          <span>{t.onlineVisitors} {onlineCount === null ? '—' : onlineCount} {t.onlineUnit}</span>
        </div>
        {#if status}
          <div class="stat">
            <span class="k">{t.fedToday}</span>
            <span class="v">{status.fed_today ?? 0} {t.times}</span>
          </div>
        {/if}
      </div>
      <button class="admin-btn" disabled={adminFeeding} on:click={onAdminFeed}>
        {adminFeeding ? t.adminFeedFeeding : t.adminFeedReady}
      </button>
      <button class="admin-btn" disabled={adminTesting} on:click={onAdminFeedTest}>
        {adminTesting ? t.adminTestFeeding : t.adminTestReady}
      </button>
      <button class="admin-btn" disabled={wetFoodFeeding} on:click={onWetFood}>
        {wetFoodFeeding ? t.wetFoodFeeding : t.wetFoodReady}
      </button>

      <div class="history">
        <div class="history-head"><div class="history-title">{t.wetReservationTitle}</div></div>
        <p class="history-note">{t.wetReservationHint}</p>
        {#if wetReservationDraft}
          <div class="wet-reservation-grid">
            <label class="auto-feed-field">
              <span>{t.wetReservationDate}</span>
              <input type="date" min={status?.server_time?.slice(0, 10)} bind:value={wetReservationDraft.date} />
            </label>
            <label class="auto-feed-field">
              <span>{t.wetReservationStart}</span>
              <input type="time" step="60" bind:value={wetReservationDraft.start} />
            </label>
            <label class="auto-feed-field">
              <span>{t.wetReservationEnd}</span>
              <input type="time" step="60" bind:value={wetReservationDraft.end} />
            </label>
          </div>
          <button class="admin-btn" disabled={savingWetReservation} on:click={onSaveWetReservation}>
            {t.wetReservationSave}
          </button>
        {/if}
        {#if wetReservationError}<p class="auto-feed-error" role="alert">{wetReservationError}</p>{/if}
        {#if wetReservations.length}
          <div class="wet-reservation-list">
            {#each wetReservations as reservation (reservation.id)}
              <div class="wet-reservation-item">
                <span>{reservation.meal_date}　{reservation.starts_at.slice(11, 16)}–{reservation.ends_at.slice(11, 16)}</span>
                <div>
                  <button type="button" on:click={() => (wetReservationDraft = { date: reservation.meal_date, start: reservation.starts_at.slice(11, 16), end: reservation.ends_at.slice(11, 16) })}>{t.wetReservationEdit}</button>
                  <button type="button" on:click={() => onCancelWetReservation(reservation.meal_date)}>{t.wetReservationCancel}</button>
                </div>
              </div>
            {/each}
          </div>
        {:else}
          <p class="auto-feed-empty">{t.wetReservationEmpty}</p>
        {/if}
      </div>

      <div class="history">
        <div class="history-head">
          <div class="history-title">{t.announcementSectionTitle}</div>
        </div>
        <textarea
          class="announcement-input"
          placeholder={t.announcementPlaceholder}
          bind:value={announcementDraft}
          maxlength="500"
        ></textarea>
        <button class="admin-btn" disabled={savingAnnouncement} on:click={onSaveAnnouncement}>
          {savingAnnouncement ? t.announcementSaving : t.announcementSaveBtn}
        </button>
      </div>

      <div class="history">
        <div class="history-head">
          <div class="history-title">{t.cooldownSectionTitle}</div>
        </div>
        <p class="history-note" id="cooldown-hint">{t.cooldownHint}</p>
        {#if cooldownDraft}
          <div class="cooldown-picker" aria-describedby="cooldown-hint">
            <label class="cooldown-digit">
              <span>{t.cooldownHundredsLabel}</span>
              <select bind:value={cooldownDraft.hundreds} on:change={normaliseCooldownDraft}>
                <option value="1">1</option>
                <option value="2">2</option>
              </select>
            </label>
            <label class="cooldown-digit">
              <span>{t.cooldownTensLabel}</span>
              <select bind:value={cooldownDraft.tens} on:change={normaliseCooldownDraft}>
                {#each cooldownTensOptions as digit}
                  <option value={digit}>{digit}</option>
                {/each}
              </select>
            </label>
            <label class="cooldown-digit">
              <span>{t.cooldownOnesLabel}</span>
              <select bind:value={cooldownDraft.ones} on:change={normaliseCooldownDraft}>
                {#each cooldownOnesOptions as digit}
                  <option value={digit}>{digit}</option>
                {/each}
              </select>
            </label>
            <span class="cooldown-unit">{t.cooldownMinutesUnit}</span>
          </div>
        {/if}
        <button class="admin-btn" disabled={savingCooldown || !cooldownDraft} on:click={onSaveCooldown}>
          {savingCooldown ? t.cooldownSaving : t.cooldownSaveBtn}
        </button>
      </div>

      <div class="history">
        <div class="history-head">
          <div class="history-title">{t.autoFeedSectionTitle}</div>
        </div>
        <p class="history-note" id="auto-feed-hint">{t.autoFeedHint}</p>
        {#if autoFeedDraft?.length}
          <div class="auto-feed-windows" aria-describedby="auto-feed-hint">
            {#each autoFeedDraft as row, index}
              <div class="auto-feed-row">
                <label class="auto-feed-field" for={`auto-feed-start-${index}`}>
                  <span>{t.autoFeedStartLabel}</span>
                  <input
                    id={`auto-feed-start-${index}`}
                    type="time"
                    min="00:00"
                    max="22:58"
                    step="60"
                    bind:value={row.start}
                    on:input={() => (autoFeedError = '')}
                  />
                </label>
                <label class="auto-feed-field" for={`auto-feed-end-${index}`}>
                  <span>{t.autoFeedEndLabel}</span>
                  <input
                    id={`auto-feed-end-${index}`}
                    type="time"
                    min="00:01"
                    max="22:59"
                    step="60"
                    bind:value={row.end}
                    on:input={() => (autoFeedError = '')}
                  />
                </label>
                <button
                  type="button"
                  class="auto-feed-remove"
                  aria-label={`${t.autoFeedRemoveBtn} ${index + 1}`}
                  title={t.autoFeedRemoveBtn}
                  on:click={() => removeAutoFeedWindow(index)}
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path d="M5 12h14" />
                  </svg>
                  <span class="auto-feed-remove-label">{t.autoFeedRemoveBtn}</span>
                </button>
              </div>
            {/each}
          </div>
        {:else}
          <p class="auto-feed-empty">{t.autoFeedEmpty}</p>
        {/if}
        {#if autoFeedError}
          <p class="auto-feed-error" role="alert" aria-live="polite">{autoFeedError}</p>
        {/if}
        <button
          type="button"
          class="auto-feed-add"
          disabled={(autoFeedDraft?.length ?? 0) >= 10}
          on:click={addAutoFeedWindow}
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 5v14M5 12h14" />
          </svg>
          {t.autoFeedAddBtn}
        </button>
        <button class="admin-btn" disabled={savingAutoFeed} on:click={onSaveAutoFeed}>
          {savingAutoFeed ? t.autoFeedSaving : t.autoFeedSaveBtn}
        </button>
      </div>

      <div class="history">
        <div class="history-head">
          <div class="history-title">{t.fastingSectionTitle}</div>
        </div>
        <button class="admin-btn" disabled={startingFasting} on:click={onStartFasting}>
          {startingFasting ? t.fastingStarting : t.fastingStartBtn}
        </button>
        <button class="admin-btn fasting-clear-btn" disabled={clearingFasting} on:click={onClearFasting}>
          {clearingFasting ? t.fastingClearing : t.fastingClearBtn}
        </button>
      </div>

      <AwayButton pet={selectedPet} token={adminToken} {status} {t} onRefresh={refresh}
        onToast={showToast} onLock={lockAdmin} disabled={startingFasting || clearingFasting} />

      <div class="history">
        <div class="history-head">
          <div class="history-title">{t.historyTitle}</div>
          <button class="history-refresh" on:click={loadHistory} disabled={historyLoading} aria-label={t.historyRefresh}>↻</button>
        </div>
        <p class="history-note">{t.historyNote}</p>
        {#if historyLoading}
          <p class="history-state">{t.historyLoading}</p>
        {:else if historyError}
          <p class="history-state">{t.historyError}</p>
        {:else if history && history.length === 0}
          <p class="history-state">{t.historyEmpty}</p>
        {:else if history}
          <ul class="history-list">
            {#each history as ts}
              <li>{formatPetkitTime(ts)}</li>
            {/each}
          </ul>
        {/if}
      </div>

      <button class="admin-lock" on:click={lockAdmin}>{t.adminLockBtn}</button>
    </section>
  {/if}

  {#if adminToken && selectedPet !== null}
    <section class="eater-editor" aria-label={t.eaterEditTitle}>
      <div class="eater-editor-head">
        <h2>{t.eaterEditTitle} · {selectedPet === 'peanut' ? t.cameraUpstairs : t.cameraDownstairs}</h2>
        <button type="button" on:click={() => loadAdminEvents(true)} disabled={adminEventsLoading} aria-label={t.eaterRefresh} title={t.eaterRefresh}>↻</button>
      </div>
      <p>{t.eaterEditHint}</p>
      {#if adminEventsError}
        <p class="history-state">{t.eaterSaveFailed}</p>
      {:else if adminEvents && adminEvents.length === 0}
        <p class="history-state">{t.eaterEmpty}</p>
      {:else if adminEvents}
        <div class="eater-event-list">
          {#each adminEvents as event (event.id)}
            <div class="eater-event-row">
              <div class="eater-event-head">
                <span>{event.fed_at.slice(0, 4)}-{formatRecordingTime(event.fed_at)}</span>
                <span>{event.source === 'admin_wet_food' ? '🥫🐟' : '🍚'} {event.eater_basis === 'default' ? t.eaterDefault(eaterNames(event.eaters)) : t.eaterMarked(eaterNames(event.eaters))}</span>
              </div>
              <div class="eater-event-actions">
                {#each eaterPets as eaterId}
                  <label class="eater-choice"><input type="checkbox" checked={(eaterDrafts[event.id] || event.eaters).includes(eaterId)} on:change={(e) => setEater(event, eaterId, e.currentTarget.checked)} />{eaterId === 'peanut' ? t.petPeanut : t.petRoll}</label>
                {/each}
                <button type="button" disabled={savingEaterId !== null || !eaterDrafts[event.id]?.length || sameEaters(eaterDrafts[event.id], event.eaters)} on:click={() => saveEventEaters(event)}>{t.eaterSave}</button>
                <button type="button" disabled={savingEaterId !== null || (event.eater_basis === 'default' && sameEaters(event.eaters, [event.pet_id]))} on:click={() => saveEventEaters(event, true)}>{t.eaterRestore}</button>
              </div>
            </div>
          {/each}
        </div>
        {#if adminEventsHasMore}
          <button class="eater-load-more" type="button" disabled={adminEventsLoading} on:click={() => loadAdminEvents(false)}>{t.eaterLoadMore}</button>
        {/if}
      {/if}
      {#if adminEventsLoading}<p class="history-state">{t.activityLoading}</p>{/if}
    </section>
  {/if}


  {#if toast}
    <div class="toast {toast.type}">{toast.text}</div>
  {/if}
</main>

{#if showAnnouncement && status?.announcement}
  <!-- svelte-ignore a11y-click-events-have-key-events -->
  <!-- svelte-ignore a11y-no-static-element-interactions -->
  <div class="modal-backdrop" role="presentation" on:click={dismissAnnouncement}>
    <!-- svelte-ignore a11y-click-events-have-key-events -->
    <!-- svelte-ignore a11y-no-static-element-interactions -->
    <div class="modal announcement-modal" role="presentation" on:click|stopPropagation>
      <button class="modal-close" on:click={dismissAnnouncement}>✕</button>
      <div class="modal-icon">📢</div>
      <p class="announcement-text">{status.announcement}</p>
    </div>
  </div>
{/if}

{#if showAdminModal}
  <!-- svelte-ignore a11y-click-events-have-key-events -->
  <!-- svelte-ignore a11y-no-static-element-interactions -->
  <div class="modal-backdrop" role="presentation" on:click={closeAdminModal}>
    <!-- svelte-ignore a11y-click-events-have-key-events -->
    <!-- svelte-ignore a11y-no-static-element-interactions -->
    <div class="modal" role="presentation" on:click|stopPropagation>
      <button class="modal-close" on:click={closeAdminModal}>✕</button>
      <div class="modal-icon">🔒</div>
      <h2>{t.secretTitle}</h2>
      <p class="modal-sub">{t.secretSub}</p>
      <input
        type="password"
        class="modal-input"
        placeholder={t.pwPlaceholder}
        bind:value={adminPassword}
        on:keydown={(e) => e.key === 'Enter' && unlockAdmin()}
      />
      {#if adminUnlockError}<p class="admin-unlock-error" role="alert">{adminUnlockError}</p>{/if}
      <button class="modal-unlock" on:click={unlockAdmin} disabled={unlockingAdmin}>{unlockingAdmin ? t.unlockingBtn : t.unlockBtn}</button>
    </div>
  </div>
{/if}

{#if showInfoModal}
  <!-- svelte-ignore a11y-click-events-have-key-events -->
  <!-- svelte-ignore a11y-no-static-element-interactions -->
  <div class="modal-backdrop" role="presentation" on:click={closeInfoModal}>
    <!-- svelte-ignore a11y-click-events-have-key-events -->
    <!-- svelte-ignore a11y-no-static-element-interactions -->
    <div class="info-modal" role="presentation" on:click|stopPropagation>
      <button class="modal-close" on:click={closeInfoModal}>✕</button>
      <div class="info-head">
        <span class="info-avatar">🐱</span>
        <div class="info-head-text">
          <h2>{ROLL_ROLL_NAME}</h2>
          <p class="info-subtitle">{t.infoSubtitle}</p>
        </div>
        <a class="info-ig" href={INSTAGRAM_URL} target="_blank" rel="noopener noreferrer">
          <svg class="info-ig-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="2" y="2" width="20" height="20" rx="5" ry="5" />
            <path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z" />
            <line x1="17.5" x2="17.51" y1="6.5" y2="6.5" />
          </svg>
          {INSTAGRAM_HANDLE}
        </a>
      </div>

      <p class="info-bio">{t.infoBio}</p>

      <div class="info-feed-box">
        <div class="info-section-title">{t.infoFeedTitle}</div>
        <p class="info-feed-text">{t.infoFeedText(status?.cooldown_minutes ?? 120)}</p>
      </div>

      <!-- svelte-ignore a11y-click-events-have-key-events -->
      <!-- svelte-ignore a11y-no-static-element-interactions -->
      <div class="info-row" role="button" tabindex="0" on:click={openRecordingsModal}>
        <span class="info-row-icon">📹</span>
        <div class="info-row-text">
          <div class="info-row-title">{t.recordingsRowTitle}</div>
          <div class="info-row-sub">{t.recordingsRowSub}</div>
        </div>
        <span class="info-row-chevron">›</span>
      </div>

      <div class="info-section-title">{t.infoPhotosTitle}</div>
      <div class="info-gallery">
        {#each PHOTOS as src}
          <!-- svelte-ignore a11y-click-events-have-key-events -->
          <!-- svelte-ignore a11y-no-static-element-interactions -->
          <img src={src} alt={ROLL_ROLL_NAME} loading="lazy" on:click={() => (lightboxSrc = src)} />
        {/each}
      </div>

      {#if HIGHLIGHT_VIDEO_URL}
        <div class="info-section-title">{t.infoHighlightTitle}</div>
        <a class="info-highlight" href={HIGHLIGHT_VIDEO_URL} target="_blank" rel="noopener noreferrer">
          ▶ {t.infoHighlightTitle}
        </a>
      {/if}
    </div>
  </div>
{/if}

{#if lightboxSrc}
  <!-- svelte-ignore a11y-click-events-have-key-events -->
  <!-- svelte-ignore a11y-no-static-element-interactions -->
  <div class="lightbox" role="presentation" on:click={() => (lightboxSrc = null)}>
    <img src={lightboxSrc} alt={ROLL_ROLL_NAME} />
  </div>
{/if}

{#if showRecordingsModal}
  <!-- svelte-ignore a11y-click-events-have-key-events -->
  <!-- svelte-ignore a11y-no-static-element-interactions -->
  <div class="modal-backdrop" role="presentation" on:click={closeRecordingsModal}>
    <!-- svelte-ignore a11y-click-events-have-key-events -->
    <!-- svelte-ignore a11y-no-static-element-interactions -->
    <div class="info-modal" role="presentation" on:click|stopPropagation>
      <button class="modal-close" on:click={closeRecordingsModal}>✕</button>
      <div class="info-head">
        <span class="info-avatar">📹</span>
        <div class="info-head-text">
          <h2>{t.recordingsTitle}</h2>
          <p class="info-subtitle">{t.recordingsSub}</p>
        </div>
      </div>

      {#if recordingsLoading}
        <p class="history-state">{t.recordingsLoading}</p>
      {:else if recordingsError}
        <p class="history-state">{t.recordingsError}</p>
      {:else}
        {#if recordingsWarning}<p class="history-state" role="status">{recordingsWarning}</p>{/if}
        {#if recordings && recordings.length === 0}
          <p class="history-state">{t.recordingsEmpty}</p>
        {:else if recordings}
        <div class="recordings-table-wrap">
          <table class="recordings-table">
            <thead>
              <tr>
                <th class="recordings-col-play"></th>
                <th>{t.recordingsColTime}</th>
                <th>{t.recordingsColCamera}</th>
              </tr>
            </thead>
            <tbody>
              {#each recordings as r}
                <!-- svelte-ignore a11y-click-events-have-key-events -->
                <!-- svelte-ignore a11y-no-static-element-interactions -->
                <tr on:click={() => (playingClip = r.filename)}>
                  <td class="recordings-col-play">▶</td>
                  <td>{formatRecordingTime(r.recorded_at)}</td>
                  <td>{r.pet_id === 'peanut' ? t.cameraUpstairs : t.cameraDownstairs}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        {/if}
      {/if}
    </div>
  </div>
{/if}

{#if playingClip}
  <!-- svelte-ignore a11y-click-events-have-key-events -->
  <!-- svelte-ignore a11y-no-static-element-interactions -->
  <div class="lightbox" role="presentation" on:click={() => (playingClip = null)}>
    <!-- svelte-ignore a11y-click-events-have-key-events -->
    <video src={`/clips/${playingClip}`} controls autoplay playsinline on:click|stopPropagation>
      <track kind="captions" />
    </video>
  </div>
{/if}

<style>
  .overview { position: relative; }
  .hint.overview-hint { margin-top: 8px; }
  .overview-grid { display: grid; grid-template-columns: 1fr; gap: 12px; }
  @media (min-width: 700px) { .overview-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .overview-admin-grid, .overview-global-grid { display: grid; grid-template-columns: 1fr; gap: 12px; width: 100%; }
  .overview-admin-grid { margin-top: 16px; }
  .overview-global-admin { margin-top: 16px; }
  .overview-global-admin h2 { align-self: stretch; margin: 0 0 4px; font-size: 20px; }
  @media (min-width: 900px) {
    .overview-admin-grid, .overview-global-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
  .overview-item { position: relative; min-width: 0; }
  .overview-feed-btn { z-index: 1; }
  .overview-card {
    position: relative;
    display: block;
    width: 100%;
    padding: 0;
    aspect-ratio: 16 / 9;
    overflow: hidden;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    background: #001f1f;
    box-shadow: var(--shadow);
    cursor: var(--cursor-pointer);
  }
  .overview-card :global(video) { width: 100%; height: 100%; object-fit: cover; pointer-events: none; }
  .sidecam-pip {
    position: absolute;
    right: 10px;
    bottom: 10px;
    z-index: 2;
    display: block;
    width: min(30%, 250px);
    aspect-ratio: 16 / 9;
    overflow: hidden;
    border: 2px solid rgba(255, 255, 255, 0.9);
    border-radius: 10px;
    background: #001f1f;
    box-shadow: 0 2px 12px rgba(0, 0, 0, 0.5);
    pointer-events: none;
  }
  .overview-card .sidecam-pip { width: 32%; }
  .sidecam-video { display: block; width: 100%; height: 100%; }
  .sidecam-video :global(video) { width: 100%; height: 100%; object-fit: cover; }
  .sidecam-label {
    position: absolute;
    bottom: 4px;
    left: 4px;
    max-width: calc(100% - 8px);
    padding: 2px 5px;
    overflow: hidden;
    color: white;
    background: rgba(0, 0, 0, 0.7);
    border-radius: 4px;
    font-size: 11px;
    line-height: 1.2;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .stage-feed-btn.upstairs-feed, .overview-feed-btn.upstairs-feed { max-width: calc(68% - 28px); }
  @media (max-width: 550px) {
    .sidecam-pip, .overview-card .sidecam-pip { width: 34%; }
    .stage-feed-btn.upstairs-feed, .overview-feed-btn.upstairs-feed { max-width: calc(66% - 36px); }
  }
  .overview-name, .overview-live {
    position: absolute;
    padding: 6px 10px;
    border-radius: 999px;
    background: rgba(0, 0, 0, 0.65);
    color: #fff;
    font-weight: 700;
  }
  .overview-name { left: 12px; top: 12px; font-size: 18px; }
  .overview-live { right: 12px; top: 12px; font-size: 12px; color: #9bf2d2; }
  .overview-live.offline { color: #ddd; }
  .camera-feed-count {
    position: absolute;
    top: 46px;
    right: 12px;
    z-index: 6;
    padding: 6px 10px;
    border-radius: 999px;
    background: rgba(0, 0, 0, 0.7);
    color: #fff;
    font-size: 12px;
    font-weight: 700;
    white-space: nowrap;
    pointer-events: none;
  }
  .stage-feed-count { top: 58px; right: 10px; }
  .music-control.header-music-control { position: static; width: 32px; height: 32px; flex-shrink: 0; }
  .pet-switch {
    display: grid;
    grid-template-columns: 52px repeat(2, minmax(0, 1fr));
    gap: 8px;
  }
  .pet-switch button {
    min-height: 44px;
    border: 1px solid var(--line);
    border-radius: 14px;
    background: var(--card-solid);
    color: var(--text);
    font-size: 16px;
    font-weight: 700;
  }
  .pet-switch button.active {
    border-color: var(--accent-strong);
    background: var(--mint);
  }
  .back-to-cameras { display: flex; align-items: center; justify-content: center; }
  .back-to-cameras svg { width: 24px; height: 24px; }
  .eater-editor { padding: 16px; border: 1px solid var(--line); border-radius: var(--radius); background: var(--card-solid); }
  .eater-editor h2 { margin: 0 0 6px; font-size: 18px; }
  .eater-editor-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .eater-editor-head button { border: 1px solid var(--line); border-radius: 8px; width: 32px; height: 32px; background: var(--bg-soft); cursor: var(--cursor-pointer); }
  .eater-editor p { margin: 0 0 12px; color: var(--text-dim); font-size: 13px; }
  .eater-event-list { display: grid; gap: 10px; max-height: 480px; overflow-y: auto; }
  .eater-event-row { padding: 10px; border: 1px solid var(--line); border-radius: 12px; background: var(--bg-soft); }
  .eater-event-head, .eater-event-actions { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .eater-event-head { margin-bottom: 8px; font-size: 13px; font-weight: 700; }
  .eater-event-actions { flex-wrap: wrap; justify-content: flex-start; }
  .eater-choice { display: inline-flex; align-items: center; gap: 4px; }
  .eater-choice input { width: auto; }
  .eater-event-actions button, .eater-load-more { padding: 9px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--mint); color: var(--text); font-weight: 700; cursor: var(--cursor-pointer); }
  .eater-event-actions button:disabled, .eater-load-more:disabled { opacity: .55; cursor: default; }
  .eater-load-more { display: block; width: 100%; margin-top: 10px; }
  .admin-downstairs-link { width: 100%; padding: 12px; border: 1px solid var(--line); border-radius: 12px; background: var(--card-solid); color: var(--text); font-weight: 700; cursor: var(--cursor-pointer); }
  .music-control {
    position: absolute;
    top: 10px;
    right: 64px;
    z-index: 2;
    width: 44px;
    height: 44px;
    border: none;
    border-radius: 50%;
    background: var(--video-control-bg);
    color: #fff;
    cursor: var(--cursor-pointer);
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .music-control svg { width: 22px; height: 22px; }
  .music-control:hover,
  .music-control:focus-visible {
    background: var(--video-control-hover);
    outline: 2px solid #fff;
    outline-offset: 2px;
  }
  .preview-banner {
    position: sticky;
    top: 8px;
    z-index: 30;
    width: 100%;
    box-sizing: border-box;
    padding: 10px 14px;
    border: 2px solid #b45309;
    border-radius: 12px;
    background: #fffbeb;
    color: #78350f;
    font-size: 13px;
    font-weight: 800;
    line-height: 1.4;
    text-align: center;
    box-shadow: 0 6px 20px rgba(120, 53, 15, 0.16);
  }
  main {
    max-width: 560px;
    margin: 0 auto;
    padding: 12px 16px 48px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  @media (min-width: 700px) {
    main {
      max-width: 900px;
      padding: 12px 24px 56px;
    }
  }
  @media (min-width: 1100px) {
    main {
      /* desktop: fill the viewport edge-to-edge instead of a centered column —
         the live view is the point, let it take the whole screen. This upscales
         past the camera's native 1728px on very wide monitors, the explicit
         trade for 佈滿畫面. */
      max-width: none;
    }
    .stage {
      /* but don't let a wide video overflow a short window — cap by viewport
         height; the video's object-fit:cover crops rather than distorts when
         the box ends up wider than 16/9 */
      max-height: calc(100vh - 160px);
    }
  }

  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .header-top {
    display: flex;
    flex: 1;
    min-width: 0;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  @media (max-width: 600px) {
    header.overview-header { gap: 6px; }
    header.overview-header .header-top,
    header.overview-header .brand,
    header.overview-header .brand-title,
    header.overview-header .header-right { gap: 4px; }
    header.overview-header .brand,
    header.overview-header .brand-title { min-width: 0; }
    header.overview-header h1 { font-size: clamp(12px, 3.8vw, 16px); }
    header.overview-header .header-music-control,
    header.overview-header .announcement-btn { width: 28px; height: 28px; }
    header.overview-header .lang-toggle button { padding: 5px 6px; font-size: 11px; }
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .logo {
    font-size: 26px;
    line-height: 1;
  }
  .brand-title {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  h1 {
    margin: 0;
    font-size: 16px;
    letter-spacing: 0.5px;
  }
  .info-btn {
    border: none;
    background: none;
    color: var(--text-dim);
    font-size: 15px;
    line-height: 1;
    cursor: var(--cursor-pointer);
    padding: 2px;
    transition: color 0.12s ease;
  }
  .info-btn:hover {
    color: var(--accent-strong);
  }

  .header-right {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .announcement-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 30px;
    height: 30px;
    padding: 0;
    border-radius: 50%;
    border: 1px solid var(--line);
    background: var(--bg-soft);
    color: var(--text-dim);
    cursor: var(--cursor-pointer);
  }
  .announcement-btn svg {
    width: 16px;
    height: 16px;
  }
  .lang-toggle {
    display: flex;
    border: 1px solid var(--line);
    border-radius: 999px;
    overflow: hidden;
  }
  .lang-toggle button {
    border: none;
    background: var(--card-solid);
    color: var(--text-dim);
    font-size: 12px;
    font-weight: 600;
    padding: 6px 10px;
    cursor: var(--cursor-pointer);
  }
  .lang-toggle button.active {
    background: var(--mint);
    color: var(--pill-green);
  }

  .live-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    font-weight: 600;
    padding: 6px 10px;
    border-radius: 999px;
    background: var(--bg-soft);
    border: 1px solid var(--line);
    color: var(--text-dim);
    white-space: nowrap;
  }
  .live-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--err);
    animation: live-pulse 1.4s ease-in-out infinite;
  }
  .live-badge.offline .live-dot {
    background: var(--text-dim);
    animation: none;
  }
  @keyframes live-pulse {
    0%, 100% {
      opacity: 1;
    }
    50% {
      opacity: 0.25;
    }
  }

  .stage {
    position: relative;
    aspect-ratio: 16 / 9;
    background: #001f1f;
    border: 1px solid var(--line);
    border-radius: var(--radius);
    overflow: hidden;
    box-shadow: var(--shadow);
  }
  .stage-cam {
    display: block;
    width: 100%;
    height: 100%;
  }
  .stage-cam :global(video) {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
  .stage-refresh {
    position: absolute;
    top: 10px;
    right: 10px;
    width: 44px;
    height: 44px;
    border-radius: 50%;
    border: none;
    background: var(--video-control-bg);
    color: #fff;
    font-size: 22px;
    line-height: 1;
    cursor: var(--cursor-pointer);
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .stage-watermark {
    position: absolute;
    bottom: 10px;
    right: 10px;
    font-size: 11px;
    font-family: ui-monospace, "SF Mono", Menlo, monospace;
    color: rgba(255, 255, 255, 0.8);
    background: rgba(0, 0, 0, 0.4);
    padding: 2px 7px;
    border-radius: 4px;
    pointer-events: none;
  }
  .stage-watermark.with-sidecam { top: 10px; bottom: auto; left: 10px; right: auto; }
  .stage-feed-btn, .overview-feed-btn {
    position: absolute;
    bottom: 14px;
    left: 14px;
    max-width: calc(100% - 28px);
    padding: 12px 20px;
    font-size: 16px;
    font-weight: 700;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    color: rgba(255, 255, 255, 0.85);
    background: var(--feed-unavailable-bg);
    backdrop-filter: blur(4px);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 999px;
    cursor: not-allowed;
    transition: transform 0.08s ease, filter 0.15s ease;
  }
  .stage-feed-btn.ready, .overview-feed-btn.ready {
    color: var(--feed-ready-text);
    background: linear-gradient(180deg, var(--accent) 0%, var(--accent-strong) 100%);
    border: none;
    cursor: var(--cursor-pointer);
  }
  .stage-feed-btn.ready:active, .overview-feed-btn.ready:active {
    transform: translateY(2px);
  }
  .stage-feed-btn:disabled {
    opacity: 0.85;
  }
  .stage-feed-btn.ready:disabled {
    opacity: 0.7;
  }
  /* admin-supplied static banner (not a copyrighted asset — a Gemini-generated
     recreation of the EVA-"非常事態" poster style), centred over the stage
     at 1.5x the original quarter-size, semi-transparent, while fasting mode
     is on */
  .fasting-overlay {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    width: 75%;
    height: 75%;
    min-width: 220px;
    min-height: 160px;
    object-fit: contain;
    opacity: 0.55;
    pointer-events: none;
    z-index: 5;
  }
  .overview-fasting-overlay { z-index: 1; }
  .overview-name, .overview-live { z-index: 3; }

  .fasting-clear-btn {
    margin-top: 6px;
    background: var(--bg-soft);
    color: var(--text);
    border: 1px solid var(--line);
  }

  .action {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
    margin-top: -6px;
  }
  .hint {
    font-size: 12.5px;
    color: var(--text-dim);
    text-align: center;
    margin: 0;
    line-height: 1.6;
  }

  /* mobile: video block stacked above the activity feed. desktop (>=1100px):
     video on the left, activity as a fixed-width right rail matching the
     video block's height, feed scrolling inside it */
  .live-layout {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .live-main {
    display: flex;
    flex-direction: column;
    gap: 12px;
    min-width: 0;
  }
  @media (min-width: 1100px) {
    .live-layout {
      flex-direction: row;
      align-items: stretch;
    }
    .live-main {
      flex: 1;
    }
    .live-layout > .activity {
      /* The video and hint set the row height. Scroll long histories inside it. */
      contain: size;
      width: 320px;
      flex-shrink: 0;
    }
  }

  .activity {
    display: flex;
    flex-direction: column;
    background: var(--card-solid);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    padding: 14px 16px;
    box-shadow: var(--shadow);
    min-height: 0;
  }
  .overview-activity {
    width: 100%;
    margin-top: 12px;
  }
  .overview-online { width: fit-content; margin: 12px auto 0; }
  .overview-activity .activity-feed {
    max-height: 340px;
  }
  .activity-camera, .activity-eater {
    padding: 2px 7px;
    border-radius: 999px;
    background: var(--accent-tint-light);
    color: var(--accent-strong);
    font-size: 11px;
    font-weight: 700;
  }
  .activity-eater {
    color: var(--text);
    background: var(--card-solid);
    box-shadow: inset 0 0 0 1px var(--line);
    overflow-wrap: anywhere;
  }
  .activity-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
  }
  .activity-title {
    font-size: 13px;
    font-weight: 700;
  }
  .activity-feed {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  @media (max-width: 1099px) {
    .activity-feed {
      max-height: 300px;
    }
  }
  .activity-state {
    margin: 0;
    font-size: 13px;
    color: var(--text-dim);
  }
  .activity-item {
    display: block;
    width: 100%;
    text-align: left;
    background: var(--bg-soft);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 10px 12px;
    cursor: var(--cursor-pointer);
    transition: border-color 0.15s ease, background-color 0.15s ease;
  }
  .activity-item:hover {
    border-color: var(--accent-strong);
    background: var(--accent-tint-light);
  }
  .activity-item-head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 4px 6px;
    margin-bottom: 3px;
  }
  .activity-time {
    font-family: ui-monospace, "SF Mono", Menlo, monospace;
    font-size: 12px;
    font-weight: 600;
    color: var(--text-dim);
  }
  .activity-who {
    font-size: 11px;
    color: var(--accent-strong);
    font-weight: 600;
  }
  .activity-item-body {
    font-size: 13px;
    line-height: 1.5;
    color: var(--text);
  }
  .activity-link {
    color: var(--accent-strong);
    font-weight: 600;
    white-space: nowrap;
  }
  /* the "fed" line has no clip to open yet — flat, non-interactive, no accent
     hover, so only the "clip ready" line looks clickable */
  .activity-item.is-fed {
    cursor: default;
  }
  .activity-item.is-fed:hover {
    border-color: var(--line);
    background: var(--bg-soft);
  }
  .activity-pending {
    font-size: 11px;
    color: var(--text-dim);
    white-space: nowrap;
  }

  .toast {
    position: fixed;
    left: 50%;
    bottom: 26px;
    transform: translateX(-50%);
    padding: 12px 20px;
    border-radius: 999px;
    font-size: 15px;
    font-weight: 600;
    box-shadow: var(--shadow);
    animation: pop 0.2s ease;
  }
  .toast.ok {
    background: var(--ok-tint);
    color: var(--ok);
    border: 1px solid var(--line);
  }
  .toast.warn {
    background: var(--warn-tint);
    color: var(--warn);
    border: 1px solid var(--line);
  }
  .toast.err {
    background: var(--err-tint);
    color: var(--err);
    border: 1px solid var(--line);
  }
  @keyframes pop {
    from {
      opacity: 0;
      transform: translate(-50%, 8px);
    }
    to {
      opacity: 1;
      transform: translate(-50%, 0);
    }
  }

  .admin-panel {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 6px;
    margin-top: -4px;
  }
  .stat {
    background: var(--card-solid);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 12px 24px;
    text-align: center;
    min-width: 160px;
    margin-bottom: 4px;
  }
  .stat .k {
    display: block;
    font-size: 12px;
    color: var(--text-dim);
    margin-bottom: 4px;
  }
  .stat .v {
    font-size: 15px;
    font-weight: 600;
  }
  .admin-stats {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
    width: 100%;
    max-width: 660px;
  }
  .admin-stats .stat {
    min-width: 0;
    margin-bottom: 0;
    padding: 12px 8px;
  }
  .online-stat {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    font-size: 15px;
    font-weight: 600;
    color: #087f47;
  }
  .online-stat.unavailable {
    color: var(--text-dim);
  }
  .online-dot {
    width: 10px;
    height: 10px;
    flex: none;
    border-radius: 50%;
    background: #18a058;
    box-shadow: 0 0 0 3px rgba(24, 160, 88, 0.15);
  }
  .online-dot.unavailable {
    background: var(--text-dim);
    box-shadow: none;
  }
  .admin-btn {
    width: 100%;
    padding: 12px;
    font-size: 14px;
    font-weight: 700;
    color: #fff;
    background: var(--gradient-teal-orange);
    border: none;
    border-radius: 12px;
    cursor: var(--cursor-pointer);
  }
  .admin-btn:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
  .admin-lock {
    background: none;
    border: none;
    color: var(--text-dim);
    font-size: 12px;
    cursor: var(--cursor-pointer);
    padding: 4px;
  }
  .history {
    width: 100%;
    background: var(--card-solid);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 14px 16px;
  }
  .history-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .history-title {
    font-size: 13px;
    font-weight: 700;
  }
  .history-refresh {
    border: none;
    background: none;
    color: var(--text-dim);
    font-size: 15px;
    line-height: 1;
    cursor: var(--cursor-pointer);
    padding: 2px 4px;
  }
  .history-refresh:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  .history-note {
    margin: 2px 0 8px;
    font-size: 11px;
    color: var(--text-dim);
  }
  .history-state {
    margin: 0;
    font-size: 13px;
    color: var(--text-dim);
  }
  .history-list {
    list-style: none;
    margin: 0;
    padding: 0;
    max-height: 200px;
    overflow-y: auto;
    font-family: ui-monospace, "SF Mono", Menlo, monospace;
    font-size: 13px;
  }
  .history-list li {
    padding: 4px 0;
    border-bottom: 1px solid var(--line);
  }
  .history-list li:last-child {
    border-bottom: none;
  }

  .modal-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.6);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 16px;
    z-index: 100;
  }
  .modal {
    position: relative;
    width: 100%;
    max-width: 340px;
    background: var(--card-solid);
    border: 1px solid var(--line);
    border-radius: 18px;
    padding: 32px 24px 24px;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 6px;
    box-shadow: var(--shadow);
  }
  .modal-close {
    position: absolute;
    top: 12px;
    right: 14px;
    background: none;
    border: none;
    color: var(--text-dim);
    font-size: 16px;
    cursor: var(--cursor-pointer);
  }
  .modal-icon {
    width: 56px;
    height: 56px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 24px;
    background: var(--gradient-teal-orange);
    margin-bottom: 6px;
  }
  .modal h2 {
    margin: 0;
    font-size: 18px;
  }
  .modal-sub {
    margin: 0 0 14px;
    font-size: 13px;
    color: var(--text-dim);
  }
  .modal-input {
    width: 100%;
    padding: 12px 14px;
    border-radius: 999px;
    border: 1px solid var(--line);
    background: var(--bg, #ffffff);
    color: inherit;
    font-size: 14px;
    margin-bottom: 14px;
    text-align: center;
  }
  .modal-unlock {
    width: 100%;
    padding: 12px;
    border: none;
    border-radius: 999px;
    font-size: 15px;
    font-weight: 700;
    color: #fff;
    background: var(--gradient-teal-orange);
    cursor: var(--cursor-pointer);
  }
  .admin-unlock-error { margin: -4px 0 10px; color: var(--err); font-size: 13px; text-align: center; }
  .announcement-text {
    margin: 0;
    font-size: 14px;
    line-height: 1.5;
    white-space: pre-line;
  }
  /* the announcement popup shares .modal with the admin unlock dialog, so
     blow up just this one (~2x) via a modifier rather than touching .modal */
  .announcement-modal {
    max-width: 640px;
    padding: 44px 40px 40px;
    gap: 10px;
  }
  .announcement-modal .modal-icon {
    width: 84px;
    height: 84px;
    font-size: 38px;
    margin-bottom: 10px;
  }
  .announcement-modal .modal-close {
    font-size: 22px;
    top: 16px;
    right: 18px;
    /* square box sized for the ✕; a transparent border is reserved up front so
       the green hover frame doesn't shift anything */
    display: flex;
    align-items: center;
    justify-content: center;
    width: 34px;
    height: 34px;
    line-height: 1;
    border: 2px solid transparent;
    border-radius: 6px;
    transition: color 0.12s ease, border-color 0.12s ease, background-color 0.12s ease;
  }
  .announcement-modal .modal-close:hover {
    color: var(--accent-strong);
    border-color: var(--accent-strong);
    /* Lattice `button-ghost` hover — emerald at 10% (primary-wash), same as
       the Instagram handle chip */
    background: var(--accent-tint);
  }
  /* same button-ghost hover on the Roll Roll info card's ✕ (and the recordings
     card, which shares .info-modal chrome) */
  .info-modal .modal-close {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 30px;
    height: 30px;
    line-height: 1;
    border: 2px solid transparent;
    border-radius: 6px;
    transition: color 0.12s ease, border-color 0.12s ease, background-color 0.12s ease;
  }
  .info-modal .modal-close:hover {
    color: var(--accent-strong);
    border-color: var(--accent-strong);
    background: var(--accent-tint);
  }
  .announcement-modal .announcement-text {
    font-size: 23px;
    line-height: 1.65;
  }
  .announcement-input {
    width: 100%;
    min-height: 72px;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid var(--line);
    background: var(--bg, #ffffff);
    color: inherit;
    font-size: 13px;
    font-family: inherit;
    resize: vertical;
    margin-bottom: 8px;
    box-sizing: border-box;
  }

  .cooldown-picker {
    display: grid;
    grid-template-columns: repeat(3, minmax(58px, 78px)) auto;
    align-items: end;
    justify-content: center;
    gap: 8px;
    margin: 10px 0 12px;
  }
  .cooldown-digit {
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 4px;
    text-align: center;
    font-size: 10px;
    font-weight: 700;
    color: var(--text-dim);
  }
  .cooldown-digit select {
    width: 100%;
    min-height: 52px;
    box-sizing: border-box;
    border: 1px solid var(--line);
    border-radius: 11px;
    padding: 6px 8px;
    background: var(--bg, #ffffff);
    color: var(--text);
    font: inherit;
    font-size: 22px;
    font-weight: 700;
    text-align: center;
  }
  .cooldown-digit select:focus-visible {
    outline: 3px solid var(--focus-ring);
    outline-offset: 2px;
  }
  .cooldown-unit {
    align-self: end;
    min-height: 52px;
    display: flex;
    align-items: center;
    font-size: 13px;
    font-weight: 700;
    color: var(--text-dim);
  }

  .wet-reservation-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 10px;
    margin: 14px 0;
  }
  .wet-reservation-grid .auto-feed-field {
    width: 220px;
    max-width: 100%;
    box-sizing: border-box;
  }
  /* iOS WebKit can count date input padding outside width: 100%. */
  @supports (-webkit-touch-callout: none) {
    .wet-reservation-grid .auto-feed-field input[type='date'] {
      width: calc(100% - 2px);
      height: 43px;
      padding: 0;
      text-align: center;
    }
    .wet-reservation-grid .auto-feed-field input[type='date']::-webkit-date-and-time-value {
      line-height: 43px;
    }
  }
  .wet-reservation-list {
    display: grid;
    gap: 8px;
    margin-top: 14px;
  }
  .wet-reservation-item {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 10px;
    border: 1px solid var(--line);
    border-radius: 10px;
  }
  .wet-reservation-item button {
    margin-left: 6px;
    padding: 6px 10px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--bg-soft);
    color: var(--text);
  }
  .auto-feed-windows {
    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-bottom: 10px;
    overflow-x: hidden;
  }
  .auto-feed-row {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) 44px;
    gap: 8px;
    align-items: end;
  }
  .auto-feed-field {
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 11px;
    font-weight: 700;
    color: var(--text-dim);
  }
  .auto-feed-field input {
    display: block;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    min-height: 44px;
    box-sizing: border-box;
    border: 1px solid var(--line);
    border-radius: 11px;
    padding: 8px 10px;
    background: var(--bg, #ffffff);
    color: inherit;
    font: inherit;
    font-size: 16px;
  }
  .auto-feed-field input:focus-visible,
  .auto-feed-add:focus-visible,
  .auto-feed-remove:focus-visible {
    outline: 3px solid var(--focus-ring);
    outline-offset: 2px;
  }
  .auto-feed-add,
  .auto-feed-remove {
    min-height: 44px;
    border: 1px solid var(--line);
    border-radius: 11px;
    background: var(--bg-soft);
    color: var(--accent-strong);
    cursor: var(--cursor-pointer);
    transition: border-color 180ms ease, background 180ms ease;
  }
  .auto-feed-add:hover,
  .auto-feed-remove:hover {
    border-color: var(--accent-strong);
    background: var(--accent-tint);
  }
  .auto-feed-add {
    width: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    margin-bottom: 8px;
    font-weight: 700;
  }
  .auto-feed-add:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  .auto-feed-remove {
    width: 44px;
    padding: 0;
    display: grid;
    place-items: center;
    color: var(--err);
  }
  .auto-feed-add svg,
  .auto-feed-remove svg {
    width: 18px;
    height: 18px;
    fill: none;
    stroke: currentColor;
    stroke-width: 2;
    stroke-linecap: round;
  }
  .auto-feed-remove-label {
    display: none;
  }
  .auto-feed-empty,
  .auto-feed-error {
    margin: 0 0 8px;
    font-size: 12px;
    line-height: 1.5;
  }
  .auto-feed-empty {
    color: var(--text-dim);
  }
  .auto-feed-error {
    color: var(--err);
    font-weight: 600;
  }

  @media (max-width: 520px) {
    .wet-reservation-grid {
      grid-template-columns: minmax(0, 1fr);
    }
    .wet-reservation-grid .auto-feed-field {
      width: 100%;
      max-width: none;
    }
    .cooldown-picker {
      grid-template-columns: repeat(3, minmax(0, 1fr)) auto;
      gap: 6px;
    }
    .cooldown-digit select {
      min-height: 48px;
      padding: 4px;
      font-size: 20px;
    }
    .cooldown-unit {
      min-height: 48px;
      font-size: 12px;
    }
    .auto-feed-row {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .auto-feed-remove {
      grid-column: 1 / -1;
      width: 100%;
      min-height: 36px;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      font-weight: 700;
    }
    .auto-feed-remove-label {
      display: inline;
    }
    .auto-feed-field input[type='time'] {
      -webkit-appearance: none;
      appearance: none;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .auto-feed-add,
    .auto-feed-remove {
      transition: none;
    }
  }

  .info-modal {
    /* ex-product-selector (Lattice Design): canvas bg, rounded.xl, spacing.xxl padding */
    position: relative;
    width: 100%;
    max-width: 660px;
    max-height: 85vh;
    overflow-y: auto;
    background: var(--bg);
    border: 1px solid var(--line);
    border-radius: 24px;
    padding: 24px;
    box-shadow: var(--shadow);
  }
  .info-head {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    margin-bottom: 10px;
    padding-right: 32px;
  }
  .info-avatar {
    font-size: 32px;
    line-height: 1;
  }
  .info-head-text {
    flex: 1;
  }
  .info-head-text h2 {
    margin: 0;
    font-size: 18px;
  }
  .info-subtitle {
    margin: 2px 0 0;
    font-size: 12px;
    color: var(--text-dim);
  }
  .info-ig {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 6px 12px;
    border-radius: 999px;
    background: var(--bg-soft);
    border: 1px solid var(--line);
    color: var(--text);
    font-size: 12px;
    font-weight: 600;
    text-decoration: none;
    white-space: nowrap;
    transition: color 0.15s ease, border-color 0.15s ease, background-color 0.15s ease;
  }
  .info-ig:hover {
    color: var(--accent-strong);
    border-color: var(--accent-strong);
    background: var(--accent-tint);
  }
  .info-ig-icon {
    width: 20px;
    height: 20px;
    flex-shrink: 0;
  }
  .info-bio {
    margin: 0 0 16px;
    font-size: 14px;
    line-height: 1.6;
  }
  .info-feed-box {
    margin-bottom: 16px;
  }
  .info-feed-box .info-section-title {
    margin-bottom: 4px;
  }
  .info-feed-text {
    margin: 0;
    font-size: 14px;
    line-height: 1.6;
  }
  .info-section-title {
    font-size: 13px;
    font-weight: 700;
    margin-bottom: 8px;
  }
  .info-gallery {
    display: flex;
    gap: 8px;
    overflow-x: auto;
    /* padding on all sides so the hover glow isn't clipped by
       overflow-x:auto (which forces overflow-y to clip too — a container
       can't scroll one axis while leaving the other visible), including
       for the first/last photo where there's no neighbour to absorb it */
    padding: 20px;
    margin: -20px -20px 0;
  }
  .info-gallery img {
    width: 110px;
    height: 110px;
    object-fit: cover;
    border-radius: 12px;
    flex-shrink: 0;
    cursor: zoom-in;
    position: relative;
    z-index: 0;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
  }
  .info-gallery img:hover {
    transform: scale(1.08);
    box-shadow: 0 0 18px 4px var(--accent-glow);
    z-index: 1;
  }
  .lightbox {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.92);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
    z-index: 200;
    cursor: zoom-out;
  }
  .lightbox img {
    max-width: 100%;
    max-height: 100%;
    object-fit: contain;
    border-radius: 8px;
  }
  .info-highlight {
    display: block;
    padding: 14px 16px;
    border-radius: 14px;
    background: var(--gradient-teal-orange);
    color: #fff;
    font-size: 14px;
    font-weight: 700;
    text-decoration: none;
    text-align: center;
  }
  .info-row {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 12px;
    margin-bottom: 16px;
    border: 1px solid var(--line);
    border-radius: 14px;
    background: var(--bg);
    cursor: var(--cursor-pointer);
    transition: border-color 0.15s ease, background-color 0.15s ease;
  }
  .info-row:hover {
    border-color: var(--accent-strong);
    background: var(--accent-tint);
  }
  .info-row-icon {
    font-size: 22px;
  }
  .info-row-text {
    flex: 1;
  }
  .info-row-title {
    font-size: 13px;
    font-weight: 700;
  }
  .info-row-sub {
    font-size: 11px;
    color: var(--text-dim);
  }
  .info-row-chevron {
    font-size: 20px;
    color: var(--text-dim);
  }
  /* ex-data-table-cell (Lattice Design): canvas header, mono-caps eyebrow
     header type, body-sm cells, spacing.sm/lg padding, hairline row border */
  .recordings-table-wrap {
    max-height: 320px;
    overflow-y: auto;
    border: 1px solid var(--line);
    border-radius: 12px;
  }
  .recordings-table {
    width: 100%;
    border-collapse: collapse;
  }
  .recordings-table thead th {
    position: sticky;
    top: 0;
    background: var(--bg-soft);
    text-align: left;
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    color: var(--text-dim);
    padding: 9px 16px;
    border-bottom: 1px solid var(--line);
  }
  .recordings-table tbody td {
    font-size: 15px;
    padding: 9px 16px;
    border-bottom: 1px solid var(--line);
  }
  .recordings-table tbody tr {
    cursor: var(--cursor-pointer);
  }
  .recordings-table tbody tr:last-child td {
    border-bottom: none;
  }
  .recordings-table tbody tr:hover td {
    background: var(--bg-soft);
  }
  .recordings-col-play {
    width: 36px;
    color: var(--accent-strong);
  }
  .lightbox video {
    max-width: 100%;
    max-height: 100%;
    border-radius: 8px;
  }
</style>
