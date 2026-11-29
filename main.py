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
    """依候選欄位名稱依序取值，找不到則回傳空字串"""
    for key in candidates:
        val = row.get(key, "")
        if val and val.strip().lower() != "nan":
            return val.strip()
    return ""


class VocabTrainerApp:
    def __init__(self, root, folder_name="test3"):
        self.root = root
        self.folder_name = folder_name
        self.root.title(f"單字隨機抽考系統 - [{self.folder_name}]")
        self.root.geometry("680x500")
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
        """讀取指定子資料夾（預設 test3）下的所有 CSV 檔案"""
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
        """建立介面"""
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
        """洗牌並開啟新的一輪（一輪內不重複）"""
        self.current_pool = self.all_words.copy()
        random.shuffle(self.current_pool)
        self.next_word(is_new_round=True)

    def next_word(self, is_new_round=False):
        """切換至下一個單字"""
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
        """顯示音標、詞性、中文解釋與補充資訊，並自動朗讀"""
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
        """使用背景執行緒進行 TTS 語音朗讀"""
        if not HAS_TTS or not self.current_word:
            return

        word_to_say = self.current_word.get("word", "")
        if not word_to_say:
            return

        def _tts_task():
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