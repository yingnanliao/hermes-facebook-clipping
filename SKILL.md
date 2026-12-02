---
name: facebook-clipping
description: "Facebook 影片與短影音（Reels / Watch / share/v）免登入萃取、個人隱私牆降級處理、1 fps 字幕條垂直拼接、官方一手查證與 Obsidian 雙層筆記（Clippings + 知識庫）自動沉澱技能。觸發關鍵字：「Facebook」、「FB」、「臉書」、「FB影片」、「FB短影音」、「Facebook Reels」、「分析FB」、「下載FB影片」、「facebook-clipping」。"
version: 1.0.0
license: MIT
metadata:
  hermes:
    tags: [facebook, reels, watch, obsidian, multimodal, yt-dlp, clippings]
---

# Facebook 影音知識萃取與 Obsidian 筆記沉澱技能 (facebook-clipping)

## 📌 技能簡介

本技能專為自動化處理 Facebook 影片與短影音（Reels / Watch / `/share/v/...` / `/share/r/...`）設計，實現「**貼一個 FB 連結 ➔ 免登入下載與抽幀 ➔ 多模態精準讀字幕 ➔ 官方一手事實校準 ➔ 沉澱為 Obsidian 雙層筆記**」的完整工作流：

1. **四階降級處置（Tiered Fallback）**：
   - **Tier 1（公開直通）**：公開粉專／Reels 影片，免登入直接以 `yt-dlp` 下載影片、音軌、關鍵影格與 1 fps 字幕拼圖。
   - **Tier 2（隱私牆診斷）**：個人帳號（`profile.php?id=...`）或報錯 `Cannot parse data` / 登入牆時，立即停止無效 HTTP 重試。
   - **Tier 3（截圖視覺反查 - 零帳號風險）**：請使用者截一張觀看畫面圖，以多模態視覺辨識標題、字幕或介面關鍵字，再用網頁搜尋逆向定位原出處與官方文件。
   - **Tier 4（安全紅線）**：**嚴禁要求使用者匯出主帳號 Cookie**，避免觸發帳號安全驗證或封鎖風險。
2. **字幕條垂直拼接技術 (Composite Subtitle Tiling)**：
   - 針對公開短影音以 1 fps 裁切底部 25% 字幕區，每 25 條拼接成一張緊湊長圖（`sub_comp_1.jpg`、`sub_comp_2.jpg`...，尺寸約 `500×2250` ≈ `1.13 MP`，安全低於常見 5.2 MP 視覺上限）。
   - **核心原則**：優先調用視覺看圖工具讀取 `sub_comp_*.jpg` 與關鍵影格，比純語音轉錄更能抵抗 BGM 雜音、消除同音錯字並看懂投影片字卡；僅當影片無內嵌字幕時，才使用同步抽出的 `.mp3` 音軌轉錄補齊。
3. **Obsidian 雙層知識沉澱與事實校準**：
   - **輸入層 (`<VAULT>/Clippings/`)**：LCDI 雙層 Frontmatter、嵌入關鍵影格、完整校正逐字稿（清洗導流廣告 CTA）與「社群說法 vs 一手官方事實」校準矩陣。
   - **消化層 (`<VAULT>/知識庫/`)**：TL;DR 摘要、Mermaid 架構圖、橫向對比矩陣、可執行 Next Actions 與至少 2 個雙向 `[[Wiki Links]]`。

---

## ⚙️ 初始化與路徑設定（首次執行必做）

1. **確認環境依賴**：在執行任何下載前，從本技能目錄執行：
   ```bash
   python scripts/facebook_extractor.py --check-env
   ```
   若回傳 `ready: false`，先安裝缺少的套件：`pip install -r requirements.txt` 與系統 `ffmpeg`。
2. **確認使用者的 Obsidian Vault 路徑**：
   - 首次使用時，先詢問使用者的 Obsidian Vault 根目錄路徑（例如 `D:\Obsidian\MyVault` 或 `~/Documents/Obsidian`），並將該路徑記錄在對話長期記憶中供後續自動複用。
   - 所有暫存下載檔（`.mp4`、`.mp3`、`frames/`、`sub_comp_*.jpg`）一律輸出至系統暫存目錄（如 `/tmp/fb_clip` 或 `%TEMP%\fb_clip`），**切勿把 >10 MB 的暫存影片直接留在 Obsidian Vault 內**。

---

## 📋 標準執行 SOP（四步工作流）

### 第一步：網址型態辨識與萃取
1. 若網址包含 `profile.php?id=`：直接判斷為個人帳號隱私牆，改走 **Tier 3**（請使用者提供螢幕截圖）。
2. 若為公開 Reels / Watch / 分享短鏈（`/reel/...`、`/watch/...`、`/share/v/...`、`/share/r/...`）：
   執行本技能目錄內的腳本：
   ```bash
   python scripts/facebook_extractor.py "<FB_URL>" --extract-frames 4 --extract-subs --download-audio --output-dir "<TEMP_DIR>"
   ```
3. 若回報 `Cannot parse data` 或登入頁面，立即轉為 **Tier 3 視覺逆向反查**；若為純文字圖文貼文（`/share/p/...` 或 `/posts/...`，`yt-dlp` 會報 `No video formats found`），改以瀏覽器或 OpenGraph 摘要擷取方式處理。

### 第二步：多模態快速閱讀、影格篩選與事實校準
1. **讀字幕長圖（首選）**：使用看圖工具依序檢視 `<TEMP_DIR>/sub_comp_1.jpg`...，還原完整口播逐字稿；若為無字幕影片，再針對 `<TEMP_DIR>/<id>.mp3` 進行語音轉錄或音訊理解。
2. **挑關鍵影格（4–8 張）**：檢視 `<TEMP_DIR>/frames/frame_*.jpg`，挑選資訊密度最高的投影片、設定畫面或數據圖，複製至：
   `<VAULT>/Clippings/attachments/YYYYMMDD｜主題｜01-簡述.jpg`
3. **一手事實校準**：透過網頁搜尋查證影片中提到的軟體限制、方案定價、數據 Benchmark、官方文件或開源專案原文，整理成「影片說法 vs 一手權威事實」對照表。

### 第三步：產出 Clippings 原始情報筆記
- **檔案路徑**：`<VAULT>/Clippings/YYYYMMDD｜Facebook短影音｜作者：主題標題.md`
- **必要 Frontmatter（LCDI 雙層規範）**：
  ```yaml
  ---
  title: "YYYYMMDD｜Facebook短影音｜作者：主題標題"
  type: "📰 Clippings"
  note_Type: "📥 原始情報"
  source: "<FB原始連結>"
  author:
    - "[[作者名稱]]"
  published: YYYY-MM-DD
  date: YYYY-MM-DD
  created: YYYY-MM-DD
  duration: "MM:SS"
  description: "一句話客觀摘要"
  tags:
    - Clippings
    - Facebook短影音
  related:
    - "[[知識庫/YYYYMMDD｜對應結構化知識標題]]"
    - "[[相關既有筆記]]"
  ---
  ```
- **內文必備區塊**：
  1. 核心摘要（3 條重點）
  2. 影音關鍵影格與圖說（`![[YYYYMMDD｜主題｜01-簡述.jpg]]`）
  3. 完整口播逐字稿（已清洗片尾訂閱、團購等推廣 CTA）
  4. 一手官方權威來源連結
  5. 客觀事實校準矩陣（Markdown 表格）

### 第四步：提煉知識庫筆記與確定性驗收
- **檔案路徑**：`<VAULT>/知識庫/YYYYMMDD｜主題核心機制：剖析與落地SOP.md`
- **必要 Frontmatter**：`type: "💡 Knowledge"`、`note_Type: "🟢 結構化知識"`、`date`、`tags`、`related`（至少 2 篇筆記）。
- **內文必備區塊**：TL;DR 摘要、Mermaid 架構／流程圖（含括號之節點標籤請用雙引號包住，避免 HTML 標籤）、核心機制深度剖析、橫向比較矩陣、可執行 Next Actions 與相關引用 `[[Wiki Links]]`。
- **寫後確定性驗收**：執行腳本檢查新產出的兩篇筆記是否符合雙層 Frontmatter 與 `[[Wiki Links]] >= 2` 規範：
  ```bash
  python scripts/vault_guardrails.py --vault "<VAULT>" --files "<Clippings新檔>" "<知識庫新檔>"
  ```
- **安全邊界**：未經使用者明確確認前，**勿主動覆寫既有的 `index.md`、`log.md` 或執行破壞性 Git 操作**；完成後向使用者回報新增筆記清單，並詢問是否需要接著登記索引或補充雙向連結。
