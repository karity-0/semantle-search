import json
import os
import re
import tkinter as tk
from tkinter import ttk

SAVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "semantle_data.json")

PARSE_RE = re.compile(r"^\s*(.+?)\s+(-?\d+(?:\.\d+)?)\s*%?\s*$")

BAR_WIDTH = 10
BAR_MAX = 100.0
CLOSE_THRESHOLD = 90.0


class SemantleSearchApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Semantle 검색 도우미")
        self.root.geometry("420x560")
        self.root.minsize(360, 400)

        self.words = {}

        self._build_ui()
        self._load()
        self._refresh()
        self.entry.focus_set()

    def _build_ui(self):
        pad = {"padx": 10, "pady": 6}

        guide = ttk.Label(
            self.root,
            text='입력:  단어 유사도 (예: 마음 50)   |   복사:  [ 개수 (예: [ 8)',
            foreground="#666",
        )
        guide.pack(anchor="w", **pad)

        top = ttk.Frame(self.root)
        top.pack(fill="x", **pad)

        self.entry = ttk.Entry(top, font=("맑은 고딕", 12))
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", self._on_add)

        add_btn = ttk.Button(top, text="추가", command=self._on_add, width=6)
        add_btn.pack(side="left", padx=(6, 0))

        mid = ttk.Frame(self.root)
        mid.pack(fill="both", expand=True, **pad)

        columns = ("rank", "word", "score", "bar")
        self.tree = ttk.Treeview(mid, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("rank", text="순위")
        self.tree.heading("word", text="단어")
        self.tree.heading("score", text="유사도")
        self.tree.heading("bar", text="막대")
        self.tree.column("rank", width=45, anchor="center", stretch=False)
        self.tree.column("word", width=150, anchor="w")
        self.tree.column("score", width=70, anchor="center", stretch=False)
        self.tree.column("bar", width=110, anchor="w", stretch=False)

        vsb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.tag_configure("close", background="#b2f2bb")
        self.tree.tag_configure("top1", background="#fff3bf")
        self.tree.tag_configure("top3", background="#fff9db")

        bottom = ttk.Frame(self.root)
        bottom.pack(fill="x", **pad)

        del_btn = ttk.Button(bottom, text="선택 삭제", command=self._on_delete)
        del_btn.pack(side="left")

        clear_btn = ttk.Button(bottom, text="전체 삭제", command=self._on_clear)
        clear_btn.pack(side="left", padx=(6, 0))

        self.status = ttk.Label(bottom, text="", foreground="#666")
        self.status.pack(side="right")

        self.tree.bind("<Delete>", lambda e: self._on_delete())
        self.root.bind("<Escape>", lambda e: self._on_clear())
        self.entry.bind("<KeyPress-slash>", self._on_delete_selected_key)
        self.tree.bind("<KeyPress-slash>", self._on_delete_selected_key)

    def _on_add(self, event=None):
        raw = self.entry.get().strip()
        if not raw:
            return

        if raw.startswith("["):
            rest = raw[1:].strip()
            if rest:
                try:
                    count = int(rest)
                except ValueError:
                    self._set_status("복사 개수를 숫자로 입력하세요 (예: [ 8)")
                    return
            else:
                count = len(self.words)
            self.entry.delete(0, tk.END)
            self._copy_top(count)
            return

        m = PARSE_RE.match(raw)
        if not m:
            self._set_status("형식 오류: '단어 유사도' 로 입력하세요")
            return

        word = m.group(1).strip()
        try:
            score = float(m.group(2))
        except ValueError:
            self._set_status("유사도를 숫자로 입력하세요")
            return

        updated = word in self.words
        self.words[word] = score
        self.entry.delete(0, tk.END)
        self._save()
        self._refresh(select_word=word)
        self._set_status(f"'{word}' {'갱신' if updated else '추가'}됨 ({score:g})")

    def _on_delete(self):
        sel = self.tree.selection()
        if not sel:
            return
        word = self.tree.item(sel[0], "values")[1]
        if word in self.words:
            del self.words[word]
            self._save()
            self._refresh()
            self._set_status(f"'{word}' 삭제됨")

    def _on_clear(self):
        if not self.words:
            return
        self.words.clear()
        self._save()
        self._refresh()
        self._set_status("전체 삭제됨")

    def _on_delete_selected_key(self, event=None):
        self._on_delete()
        return "break"

    def _copy_top(self, count):
        if not self.words:
            self._set_status("복사할 단어가 없습니다")
            return
        if count <= 0:
            self._set_status("복사 개수는 1 이상이어야 합니다")
            return
        ordered = sorted(self.words.items(), key=lambda kv: (-kv[1], kv[0]))
        top = ordered[:count]
        text = "\n".join(f"{rank}. {word} {score:g}"
                         for rank, (word, score) in enumerate(top, start=1))
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self._set_status(f"상위 {len(top)}개 복사됨")

    def _refresh(self, select_word=None):
        for item in self.tree.get_children():
            self.tree.delete(item)

        ordered = sorted(self.words.items(), key=lambda kv: (-kv[1], kv[0]))

        target_item = None
        for rank, (word, score) in enumerate(ordered, start=1):
            if score >= CLOSE_THRESHOLD:
                tag = "close"
            elif rank == 1:
                tag = "top1"
            elif rank <= 3:
                tag = "top3"
            else:
                tag = ""
            bar = self._bar(score)
            item = self.tree.insert(
                "", "end", values=(rank, word, f"{score:g}", bar), tags=(tag,)
            )
            if word == select_word:
                target_item = item

        if target_item:
            self.tree.selection_set(target_item)
            self.tree.see(target_item)

    @staticmethod
    def _bar(score):
        ratio = max(0.0, min(1.0, score / BAR_MAX))
        filled = round(ratio * BAR_WIDTH)
        return "█" * filled + "░" * (BAR_WIDTH - filled)

    def _set_status(self, text):
        self.status.config(text=text)

    def _save(self):
        try:
            with open(SAVE_PATH, "w", encoding="utf-8") as f:
                json.dump(self.words, f, ensure_ascii=False, indent=2)
        except OSError as e:
            self._set_status(f"저장 실패: {e}")

    def _load(self):
        if not os.path.exists(SAVE_PATH):
            return
        try:
            with open(SAVE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                self.words = {str(k): float(v) for k, v in data.items()}
        except (OSError, ValueError) as e:
            self._set_status(f"불러오기 실패: {e}")


def main():
    root = tk.Tk()
    SemantleSearchApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
