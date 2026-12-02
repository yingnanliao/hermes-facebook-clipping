# hermes-facebook-clipping

讓 **Hermes Agent**（以及其他支援 Agent Skills 標準的 AI 助理）具備「**貼一個 Facebook 影片／Reels 連結 ➔ 免登入下載抽幀 ➔ 1 fps 字幕條拼圖多模態讀字 ➔ 官方一手查證 ➔ 寫入 Obsidian 雙層筆記**」的完整能力包。

---

## ✨ 為什麼這套方法比純語音轉錄更準？

單純下載音檔跑 Whisper 容易受到背景音樂（BGM）干擾，出現同音錯字（例如「坐副駕」聽成「做副駕」），也會漏掉畫面上的操作選單與投影片圖表。本技能結合兩項設計：

1. **字幕條垂直拼接（Composite Subtitle Tiling）**：以 `1 fps` 裁切影片底部字幕區並每 25 條拼成一張長圖（約 `500×2250`），讓具備視覺能力的模型直接看圖讀字幕，精準度極高且能同步看懂畫面字卡。
2. **雙層知識沉澱 ＋ 一手事實校準**：自動產出 **Clippings 原始情報筆記**（含關鍵影格附件、校正逐字稿與「影片說法 vs 官方一手文件」校準矩陣）與 **知識庫結構化筆記**（TL;DR、Mermaid 架構圖、橫向比較表、Next Actions 與雙向 `[[Wiki Links]]`）。

---

## 🚀 方法一：直接貼網址給 Hermes Agent 學（最推薦）

把這段話連同本倉庫網址直接貼進你的 Hermes Agent 對話框：

> 請幫我安裝並學會這套 Facebook 影音筆記技能：`https://github.com/yingnanliao/hermes-facebook-clipping`
>
> 1. 使用 `hermes skills install yingnanliao/hermes-facebook-clipping/ --category media --yes`（注意結尾需帶斜線 `/`；也可直接 `git clone` 或下載本專案到 Hermes 技能目錄 `skills/media/facebook-clipping/`）。
> 2. 執行 `python scripts/facebook_extractor.py --check-env` 檢查我電腦上的 `yt-dlp`、`Pillow` 與 `ffmpeg` 是否齊全；若有缺少請協助安裝或告訴我怎麼補齊。
> 3. 問我一次我的 **Obsidian Vault 資料夾路徑**並記起來，之後只要我貼任何 Facebook Reels / Watch 連結給你，就照 `SKILL.md` 流程產出雙層筆記到我的 Obsidian。

---

## 🛠️ 方法二：手動一行安裝（CLI）

### 1. 安裝 Skill 到 Hermes Agent
```bash
hermes skills install yingnanliao/hermes-facebook-clipping/ --category media --yes
```
*(若習慣帶名稱寫法，亦可執行 `hermes skills install yingnanliao/hermes-facebook-clipping/facebook-clipping --category media --yes`。)*

### 2. 安裝本機依賴
```bash
pip install -r requirements.txt
```
另請確認系統已安裝 **`ffmpeg`** 並加入環境變數 `PATH`（Windows 可用 `winget install Gyan.FFmpeg`；macOS 可用 `brew install ffmpeg`）。

檢查環境是否就緒：
```bash
python scripts/facebook_extractor.py --check-env
```

---

## 📂 專案結構

```text
hermes-facebook-clipping/
├── SKILL.md                      # 技能核心 SOP 與 Obsidian 雙層輸出合約
├── README.md                     # 本說明文件
├── requirements.txt              # Python 依賴 (yt-dlp, Pillow)
├── LICENSE                       # MIT License
└── scripts/
    ├── facebook_extractor.py     # FB 免登入解析、關鍵影格抽取與 1 fps 字幕條拼接
    └── vault_guardrails.py       # 寫入後確定性檢查（雙層 Frontmatter / Wiki Links >= 2 / <10MB）
```

---

## 💡 使用前提與安全邊界

- **模型能力建議**：建議為 Hermes 配置支援 **Vision（圖片理解）** 與 **Web Search（網頁查證）** 的模型路由，才能發揮字幕長圖閱讀與官方事實校準的完整實力（無字幕影片則會以同步提取的 `.mp3` 補齊）。
- **個人帳號隱私牆（`profile.php?id=...`）**：Facebook 對非公開／個人帳號 Reels 會強制導向登入頁；遇到時本技能會自動改走「請你截一張畫面圖 ➔ 視覺反查」流程，**絕對不會要求匯出你的主帳號 Cookie**。
- **Vault 目錄建議**：腳本預設產出會寫入你 Obsidian Vault 底下的 `Clippings/`（含 `Clippings/attachments/`）與 `知識庫/`，不存在的資料夾可視需要預先建立。
