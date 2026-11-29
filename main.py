import os
import csv
import glob
import random
import threading
import tkinter as tk
from tkinter import ttk, messagebox

# 嘗試載入離線語音發音套件
try:
    import pyttsx3
    HAS_TTS = True
except ImportError:
    HAS_TTS = False


def pick_field(row: dict, candidates: list[str]) -> str:
    """依候選欄位名稱順序從資料列中取得有效的欄位值。

    會依序比對候選欄位名稱，跳過空字串、純空白或大小寫不拘的 "nan" 值，
    並回傳第一個符合條件且去除前後空白的字串。

    Args:
        row (dict): 代表單筆 CSV 資料列的字典，鍵為欄位名稱，值為對應的欄位內容。
        candidates (list[str]): 欲搜尋的候選欄位名稱清單，依優先順序排列。

    Returns:
        str: 第一個找到的有效欄位值（已去除前後空白）；若所有候選欄位皆無有效值，則回傳空字串 ""。
    """
    for key in candidates:
        val = row.get(key, "")
        if val and val.strip().lower() != "nan":
            return val.strip()
    return ""


class VocabTrainerApp:
    """單字隨機抽考系統的桌面應用程式類別（基於 Tkinter）。"""

    def __init__(self, root: tk.Tk, folder_name: str = "test3"):
        """初始化單字抽考應用程式、載入單字庫並建構圖形化介面。

        設定主視窗屬性與內部狀態變數後，自動讀取指定資料夾內的 CSV 單字檔並建立 UI。
        若成功載入單字資料則立即開啟第一輪抽考；若無資料則彈出警告視窗提醒使用者。

        Args:
            root (tk.Tk): Tkinter 的主視窗根元件實例。
            folder_name (str, optional): 存放單字 CSV 檔案的子資料夾名稱（相對於本程式所在目錄）。
                預設為 "test3"。
        """
        self.root = root
        self.folder_name = folder_name
        self.root.title(f"單字隨機抽考系統 - [{self.folder_name}]")
        self.root.geometry("800x600")
        self.root.configure(bg="#F5F7FA")

        # 狀態變數
        self.all_words = []
        self.current_pool = []
        self.current_word = None
        self.round_count = 1
        self.answer_shown = False

        # 初始化資料與介面
        self.load_csv_from_folder()
        self.setup_ui()

        if self.all_words:
            self.start_new_round()
        else:
            messagebox.showwarning(
                "找不到單字資料",
                f"請確認程式所在目錄下的「{self.folder_name}」資料夾存在，且內有包含單字的 .csv 檔案！"
            )

    def load_csv_from_folder(self):
        """掃描並讀取指定子資料夾下的所有 CSV 檔案，將單字資料標準化後存入題庫。

        自動定位程式所在目錄下的 `self.folder_name` 資料夾，依序嘗試 `utf-8-sig`、
        `utf-8` 與 `big5` 編碼解析所有 `.csv` 檔案。每筆有效資料會透過 `pick_field`
        對應多組常見中英文欄位名稱，正規化為統一格式後加入 `self.all_words`。
        若目標資料夾不存在或讀取單一檔案失敗，將略過而不中斷程式。

        Side Effects:
            - 修改 `self.all_words`：將解析成功的標準化單字字典（包含 word、pos、
              phonetic、meaning、example、focus 與 _source 鍵值）附加至清單中。
        """
        base_dir = os.path.dirname(os.path.abspath(__file__))
        target_dir = os.path.join(base_dir, self.folder_name)

        if not os.path.isdir(target_dir):
            return

        csv_files = glob.glob(os.path.join(target_dir, "*.csv"))

        for file_path in csv_files:
            for enc in ["utf-8-sig", "utf-8", "big5"]:
                try:
                    with open(file_path, mode="r", encoding=enc, newline="") as f:
                        reader = csv.DictReader(f)
                        for row in reader:
                            clean_row = {
                                k.strip(): (v.strip() if v else "")
                                for k, v in row.items()
                                if k
                            }
                            word = pick_field(clean_row, ["英文單字", "單字", "Word", "word"])
                            if not word:
                                continue

                            normalized = {
                                "word": word,
                                "pos": pick_field(clean_row, ["詞性", "Part of Speech", "pos"]),
                                "phonetic": pick_field(clean_row, ["音標", "Phonetic", "phonetic"]),
                                "meaning": pick_field(clean_row, ["中文", "中文解釋", "Meaning", "meaning"]),
                                "example": pick_field(clean_row, ["例句", "Example", "example"]),
                                "focus": pick_field(clean_row, ["實戰考點與解析", "TOEIC Focus", "Notes", "notes"]),
                                "_source": os.path.basename(file_path),
                            }
                            self.all_words.append(normalized)
                    break
                except Exception:
                    continue

    def setup_ui(self):
        """建立應用程式的圖形化使用者介面（GUI）元件與鍵盤快捷鍵綁定。

        介面由上至下分為三個主要區塊：
        1. 頂部狀態列：顯示目前輪次 (`lbl_round`) 與本輪作答進度 (`lbl_progress`)。
        2. 中央單字卡片區：顯示資料來源、英文單字、音標與詞性、中文解釋，以及唯讀的例句/考點文字框 (`txt_notes`)。
        3. 底部操作按鈕列：提供「發音 (S)」、「查看答案 (Space)」與「下一個單字 (Enter)」按鈕。
           若環境未安裝 `pyttsx3`，發音按鈕將自動設為停用狀態。

        Side Effects:
            - 在 `self.root` 上建立並配置所有 Tkinter UI 元件屬性。
            - 綁定 `<space>`、`<Return>`、`"s"` 與 `"S"` 鍵盤事件至對應的操作方法。
        """
        top_frame = tk.Frame(self.root, bg="#2C3E50", height=45)
        top_frame.pack(fill=tk.X)
        top_frame.pack_propagate(False)

        self.lbl_round = tk.Label(
            top_frame, text="第 1 輪", fg="#ECF0F1", bg="#2C3E50", font=("Microsoft JhengHei", 11, "bold")
        )
        self.lbl_round.pack(side=tk.LEFT, padx=20)

        self.lbl_progress = tk.Label(
            top_frame, text="進度：0 / 0", fg="#ECF0F1", bg="#2C3E50", font=("Microsoft JhengHei", 11)
        )
        self.lbl_progress.pack(side=tk.RIGHT, padx=20)

        card_frame = tk.Frame(self.root, bg="#FFFFFF", bd=1, relief=tk.SOLID)
        card_frame.pack(fill=tk.BOTH, expand=True, padx=25, pady=20)

        self.lbl_source = tk.Label(
            card_frame, text="", fg="#95A5A6", bg="#FFFFFF", font=("Consolas", 9)
        )
        self.lbl_source.pack(anchor=tk.NE, padx=12, pady=(8, 0))

        self.lbl_word = tk.Label(
            card_frame, text="Ready?", fg="#1A252F", bg="#FFFFFF", font=("Segoe UI", 34, "bold")
        )
        self.lbl_word.pack(pady=(15, 5))

        self.lbl_phonetic_pos = tk.Label(
            card_frame, text="", fg="#5D6D7E", bg="#FFFFFF", font=("Segoe UI", 14)
        )
        self.lbl_phonetic_pos.pack(pady=(0, 15))

        ttk.Separator(card_frame, orient="horizontal").pack(fill=tk.X, padx=30, pady=5)

        self.lbl_meaning = tk.Label(
            card_frame, text="", fg="#D35400", bg="#FFFFFF", font=("Microsoft JhengHei", 18, "bold"), wraplength=580
        )
        self.lbl_meaning.pack(pady=(15, 10))

        note_frame = tk.Frame(card_frame, bg="#FFFFFF")
        note_frame.pack(fill=tk.BOTH, expand=True, padx=30, pady=(5, 15))

        self.txt_notes = tk.Text(
            note_frame, height=6, bg="#F8F9F9", fg="#2C3E50", font=("Microsoft JhengHei", 11),
            wrap=tk.WORD, relief=tk.FLAT, padx=12, pady=10, state=tk.DISABLED
        )
        self.txt_notes.pack(fill=tk.BOTH, expand=True)

        btn_frame = tk.Frame(self.root, bg="#F5F7FA")
        btn_frame.pack(fill=tk.X, padx=25, pady=(0, 20))

        self.btn_speak = tk.Button(
            btn_frame, text="🔊 發音 (S)", command=self.speak_word,
            bg="#3498DB", fg="white", activebackground="#2980B9", activeforeground="white",
            font=("Microsoft JhengHei", 11, "bold"), width=13, height=2, relief=tk.FLAT, cursor="hand2"
        )
        self.btn_speak.pack(side=tk.LEFT, padx=(0, 10))
        if not HAS_TTS:
            self.btn_speak.config(state=tk.DISABLED, text="未安裝語音套件")

        self.btn_show = tk.Button(
            btn_frame, text="👁 查看答案 (Space)", command=self.show_answer,
            bg="#F39C12", fg="white", activebackground="#D68910", activeforeground="white",
            font=("Microsoft JhengHei", 11, "bold"), width=18, height=2, relief=tk.FLAT, cursor="hand2"
        )
        self.btn_show.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=10)

        self.btn_next = tk.Button(
            btn_frame, text="下一個單字 ➔ (Enter)", command=self.next_word,
            bg="#2ECC71", fg="white", activebackground="#27AE60", activeforeground="white",
            font=("Microsoft JhengHei", 11, "bold"), width=18, height=2, relief=tk.FLAT, cursor="hand2"
        )
        self.btn_next.pack(side=tk.RIGHT, padx=(10, 0))

        self.root.bind("<space>", lambda e: self.show_answer())
        self.root.bind("<Return>", lambda e: self.next_word())
        self.root.bind("s", lambda e: self.speak_word())
        self.root.bind("S", lambda e: self.speak_word())

    def start_new_round(self):
        """複製完整單字庫並隨機洗牌，開啟新一輪不重複的抽考。

        Side Effects:
            - 重設 `self.current_pool` 為 `self.all_words` 的隨機排列複本。
            - 呼叫 `self.next_word(is_new_round=True)` 抽取並顯示該輪的第一個單字。
        """
        self.current_pool = self.all_words.copy()
        random.shuffle(self.current_pool)
        self.next_word(is_new_round=True)

    def next_word(self, is_new_round: bool = False):
        """從當前題庫池抽取下一個單字並重置卡片顯示狀態。

        若題庫為空則直接返回；若當前輪次的單字池 (`self.current_pool`) 已抽完，
        則遞增輪次計數、彈出完成提示視窗，並自動呼叫 `start_new_round()` 進入下一輪。
        抽取新單字後會隱藏中文解釋與筆記內容，等待使用者作答。

        Args:
            is_new_round (bool, optional): 標記是否為新輪次的首次抽題。預設為 False。

        Side Effects:
            - 從 `self.current_pool` 彈出一筆單字指派給 `self.current_word`。
            - 重設 `self.answer_shown` 為 False。
            - 更新介面上的輪次、進度百分比、檔案來源與題目單字，並清空答案與筆記區。
        """
        if not self.all_words:
            return

        if not self.current_pool:
            self.round_count += 1
            messagebox.showinfo(
                "本輪完成！",
                f"恭喜完成第 {self.round_count - 1} 輪所有單字！\n即將重新洗牌開始第 {self.round_count} 輪。"
            )
            self.start_new_round()
            return

        self.current_word = self.current_pool.pop()
        self.answer_shown = False

        total = len(self.all_words)
        done = total - len(self.current_pool)
        self.lbl_round.config(text=f"第 {self.round_count} 輪")
        self.lbl_progress.config(text=f"本輪進度：{done} / {total}")

        self.lbl_source.config(text=f"來源：{self.current_word.get('_source', '')}")
        self.lbl_word.config(text=self.current_word.get("word", ""))
        self.lbl_phonetic_pos.config(text="（點擊「查看答案」顯示音標與解釋）")
        self.lbl_meaning.config(text="")

        self.txt_notes.config(state=tk.NORMAL)
        self.txt_notes.delete("1.0", tk.END)
        self.txt_notes.config(state=tk.DISABLED)

    def show_answer(self):
        """顯示當前單字的完整解答資訊，並觸發語音朗讀。

        若目前無抽考單字或答案已經顯示 (`self.answer_shown` 為 True)，則不重複執行。
        顯示內容包含音標、詞性、中文解釋，以及例句與實戰考點解析（若有資料），
        最後自動呼叫 `speak_word()` 朗讀該單字。

        Side Effects:
            - 將 `self.answer_shown` 設為 True。
            - 更新 `lbl_phonetic_pos`、`lbl_meaning` 與 `txt_notes` 的介面顯示內容。
            - 呼叫 `self.speak_word()` 播放單字發音。
        """
        if not self.current_word or self.answer_shown:
            return

        self.answer_shown = True
        phonetic = self.current_word.get("phonetic", "")
        pos = self.current_word.get("pos", "")
        meaning = self.current_word.get("meaning", "")
        example = self.current_word.get("example", "")
        focus = self.current_word.get("focus", "")

        meta_parts = [p for p in [phonetic, f"[{pos}]" if pos else ""] if p]
        self.lbl_phonetic_pos.config(text="    ".join(meta_parts))
        self.lbl_meaning.config(text=meaning if meaning else "（此筆無中文解釋）")

        extra_lines = []
        if example:
            extra_lines.append(f"📝 例句：{example}")
        if focus:
            extra_lines.append(f"💡 考點/解析：{focus}")

        self.txt_notes.config(state=tk.NORMAL)
        self.txt_notes.delete("1.0", tk.END)
        if extra_lines:
            self.txt_notes.insert(tk.END, "\n\n".join(extra_lines))
        self.txt_notes.config(state=tk.DISABLED)

        self.speak_word()

    def speak_word(self):
        """透過背景守護執行緒（Daemon Thread）使用離線 TTS 引擎朗讀當前單字。

        檢查環境是否支援語音合成 (`HAS_TTS`) 且目前存在有效單字後，
        啟動獨立的背景執行緒初始化 `pyttsx3` 引擎（語速設為 145）進行朗讀，
        避免阻塞 Tkinter 主執行緒造成介面凍結。若語音引擎發生例外則靜默處理。

        Side Effects:
            - 建立並啟動一個背景 `threading.Thread` 執行語音播放任務。
        """
        if not HAS_TTS or not self.current_word:
            return

        word_to_say = self.current_word.get("word", "")
        if not word_to_say:
            return

        def _tts_task():
            """在背景執行緒中初始化 pyttsx3 引擎並執行單字語音合成。"""
            try:
                engine = pyttsx3.init()
                engine.setProperty("rate", 145)
                engine.say(word_to_say)
                engine.runAndWait()
            except Exception:
                pass

        threading.Thread(target=_tts_task, daemon=True).start()


if __name__ == "__main__":
    root = tk.Tk()
    app = VocabTrainerApp(root, folder_name="test3")
    root.mainloop()