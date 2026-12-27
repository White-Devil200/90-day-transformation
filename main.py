__version__ = "1.0.0"

import os
import sqlite3
from datetime import date, datetime, timedelta

from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.utils import get_color_from_hex
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView
from kivy.uix.screenmanager import ScreenManager, Screen, FadeTransition
from kivy.uix.popup import Popup
from kivy.graphics import Color, RoundedRectangle, Line

# ---------- Theme ----------
BG = "#0B1020"
PANEL = "#141C30"
PANEL_2 = "#1B2740"
ACCENT = "#7C8CFF"
MINT = "#49D7B0"
TEXT = "#F4F6FF"
MUTED = "#9AA7C2"
DANGER = "#FF7188"
GOLD = "#F4C66A"

def rgba(hex_color):
    return get_color_from_hex(hex_color)

def label(text, size=14, color=TEXT, bold=False, **kwargs):
    halign = kwargs.pop("halign", "left")
    valign = kwargs.pop("valign", "middle")
    return Label(
        text=str(text), font_size=dp(size), color=rgba(color),
        bold=bold, halign=halign, valign=valign,
        **kwargs
    )

class Card(BoxLayout):
    def __init__(self, bg=PANEL, radius=18, **kwargs):
        super().__init__(**kwargs)
        self.bg = bg
        self.radius = radius
        with self.canvas.before:
            self._color = Color(*rgba(bg))
            self._rect = RoundedRectangle(pos=self.pos, size=self.size,
                                          radius=[dp(radius)])
        self.bind(pos=self._update, size=self._update)

    def _update(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size

class ActionButton(Button):
    def __init__(self, text, bg=ACCENT, fg=TEXT, **kwargs):
        super().__init__(text=text, **kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = rgba(bg)
        self.color = rgba(fg)
        self.font_size = dp(13)
        self.bold = True
        self.size_hint_y = None
        self.height = dp(44)

class SmallLabel(Label):
    def __init__(self, text="", color=MUTED, size=12, **kwargs):
        super().__init__(text=text, color=rgba(color), font_size=dp(size),
                         halign="left", valign="middle", **kwargs)

class Store:
    def __init__(self, path):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.setup()

    def setup(self):
        c = self.conn.cursor()
        c.execute("""CREATE TABLE IF NOT EXISTS settings
                     (key TEXT PRIMARY KEY, value TEXT NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS habits
                     (id INTEGER PRIMARY KEY AUTOINCREMENT,
                      name TEXT NOT NULL, category TEXT NOT NULL,
                      active INTEGER DEFAULT 1)""")
        c.execute("""CREATE TABLE IF NOT EXISTS completions
                     (habit_id INTEGER NOT NULL, day TEXT NOT NULL,
                      done INTEGER NOT NULL DEFAULT 0,
                      PRIMARY KEY(habit_id, day))""")
        c.execute("""CREATE TABLE IF NOT EXISTS journal
                     (day TEXT PRIMARY KEY, note TEXT NOT NULL)""")
        self.conn.commit()
        defaults = {
            "start_date": date.today().isoformat(),
            "study_target": "3",
            "exercise_target": "1",
        }
        for k, v in defaults.items():
            c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
        self.conn.commit()
        if not c.execute("SELECT id FROM habits LIMIT 1").fetchone():
            seed = [
                ("Morning routine", "DISCIPLINE"),
                ("Exercise / workout", "FITNESS"),
                ("Running or walking", "FITNESS"),
                ("Academic study", "STUDY"),
                ("Job preparation", "STUDY"),
                ("Reading", "GROWTH"),
                ("Daily reflection", "GROWTH"),
            ]
            c.executemany("INSERT INTO habits(name,category) VALUES(?,?)", seed)
            self.conn.commit()

    def setting(self, key):
        row = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else ""

    def set_setting(self, key, value):
        self.conn.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)",
                          (key, str(value)))
        self.conn.commit()

    def habits(self):
        return self.conn.execute("SELECT * FROM habits WHERE active=1 ORDER BY id").fetchall()

    def completion(self, habit_id, day):
        row = self.conn.execute(
            "SELECT done FROM completions WHERE habit_id=? AND day=?",
            (habit_id, day)).fetchone()
        return bool(row["done"]) if row else False

    def toggle(self, habit_id, day):
        done = not self.completion(habit_id, day)
        self.conn.execute("""INSERT OR REPLACE INTO completions
                             (habit_id,day,done) VALUES(?,?,?)""",
                          (habit_id, day, int(done)))
        self.conn.commit()
        return done

    def day_stats(self, day):
        total = self.conn.execute("SELECT COUNT(*) n FROM habits WHERE active=1").fetchone()["n"]
        done = self.conn.execute("""SELECT COUNT(*) n FROM completions c
            JOIN habits h ON h.id=c.habit_id
            WHERE c.day=? AND c.done=1 AND h.active=1""", (day,)).fetchone()["n"]
        return done, total

    def weekly(self):
        rows = []
        for offset in range(6, -1, -1):
            d = date.today() - timedelta(days=offset)
            done, total = self.day_stats(d.isoformat())
            rows.append((d.strftime("%a"), done, total))
        return rows

    def save_note(self, day, note):
        self.conn.execute("INSERT OR REPLACE INTO journal(day,note) VALUES(?,?)",
                          (day, note))
        self.conn.commit()

    def get_note(self, day):
        row = self.conn.execute("SELECT note FROM journal WHERE day=?", (day,)).fetchone()
        return row["note"] if row else ""

class BaseScreen(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.root_box = BoxLayout(orientation="vertical", spacing=dp(12),
                                  padding=[dp(18), dp(14), dp(18), dp(10)])
        self.add_widget(self.root_box)

    def header(self, title, subtitle="YOUR NEXT 90 DAYS START NOW"):
        top = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(62),
                        spacing=dp(2))
        top.add_widget(label(title, 23, TEXT, True))
        top.add_widget(label(subtitle, 10, MUTED, True))
        self.root_box.add_widget(top)

    def scroll_area(self):
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        content = BoxLayout(orientation="vertical", size_hint_y=None,
                            spacing=dp(12), padding=[0, 0, 0, dp(12)])
        content.bind(minimum_height=content.setter("height"))
        scroll.add_widget(content)
        self.root_box.add_widget(scroll)
        return content

class DashboardScreen(BaseScreen):
    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.header("Your transformation")
        self.content = self.scroll_area()
        self.refresh()

    def refresh(self):
        self.content.clear_widgets()
        today = date.today().isoformat()
        start = date.fromisoformat(self.app.store.setting("start_date"))
        day_no = max(1, min(90, (date.today() - start).days + 1))
        remaining = max(0, 90 - day_no)
        done, total = self.app.store.day_stats(today)
        pct = int(done * 100 / total) if total else 0

        hero = Card(orientation="vertical", padding=dp(18), spacing=dp(9),
                    size_hint_y=None, height=dp(190), bg=PANEL_2)
        hero.add_widget(label("YOUR 90-DAY JOURNEY", 11, MINT, True))
        row = BoxLayout(size_hint_y=None, height=dp(62), spacing=dp(8))
        left = BoxLayout(orientation="vertical")
        left.add_widget(label(f"DAY {day_no:02d}", 30, TEXT, True))
        left.add_widget(label(f"{remaining} days remaining", 12, MUTED))
        row.add_widget(left)
        ring = Card(orientation="vertical", size_hint=(None, None),
                    size=(dp(78), dp(66)), padding=dp(6), bg=BG)
        ring.add_widget(label(f"{int(day_no/90*100)}%", 20, MINT, True,
                              halign="center"))
        row.add_widget(ring)
        hero.add_widget(row)
        hero.add_widget(label(f"{pct}% of today's habits completed", 12, MUTED))
        self.content.add_widget(hero)

        stats = GridLayout(cols=2, spacing=dp(10), size_hint_y=None, height=dp(92))
        stats.add_widget(self.stat_card("TODAY", f"{done}/{total}", "habits done"))
        stats.add_widget(self.stat_card("CHALLENGE", f"{day_no}/90", "days elapsed"))
        self.content.add_widget(stats)

        self.content.add_widget(label("Today's focus", 17, TEXT, True,
                                      size_hint_y=None, height=dp(28)))
        for habit in self.app.store.habits()[:4]:
            is_done = self.app.store.completion(habit["id"], today)
            line = Card(orientation="horizontal", padding=[dp(13), dp(8)],
                        spacing=dp(10), size_hint_y=None, height=dp(58))
            info = BoxLayout(orientation="vertical", spacing=dp(1))
            info.add_widget(label(habit["name"], 13, TEXT, True))
            info.add_widget(label(habit["category"], 9, MUTED, True))
            line.add_widget(info)
            btn = ActionButton("DONE" if is_done else "MARK",
                               bg=MINT if is_done else PANEL_2,
                               fg=BG if is_done else TEXT, size_hint_x=None, width=dp(82))
            btn.bind(on_release=lambda _b, hid=habit["id"]: self.quick_toggle(hid))
            line.add_widget(btn)
            self.content.add_widget(line)

        self.content.add_widget(ActionButton("Open habit tracker", bg=ACCENT,
                                             on_release=lambda *_: self.app.go("habits")))

    def stat_card(self, title, value, caption):
        card = Card(orientation="vertical", padding=dp(12), spacing=dp(2),
                    size_hint_y=None, height=dp(92))
        card.add_widget(label(title, 9, MUTED, True))
        card.add_widget(label(value, 22, TEXT, True))
        card.add_widget(label(caption, 10, MUTED))
        return card

    def quick_toggle(self, hid):
        self.app.store.toggle(hid, date.today().isoformat())
        self.refresh()

class HabitsScreen(BaseScreen):
    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.header("Daily habits", "SMALL ACTIONS. COMPOUNDED RESULTS.")
        self.content = self.scroll_area()
        self.refresh()

    def refresh(self):
        self.content.clear_widgets()
        today = date.today().isoformat()
        done, total = self.app.store.day_stats(today)
        summary = Card(orientation="vertical", padding=dp(15), spacing=dp(5),
                       size_hint_y=None, height=dp(82))
        summary.add_widget(label(f"{done} of {total} completed", 18, TEXT, True))
        summary.add_widget(label("Tap a habit to update today's progress.", 11, MUTED))
        self.content.add_widget(summary)
        for habit in self.app.store.habits():
            checked = self.app.store.completion(habit["id"], today)
            card = Card(orientation="horizontal", padding=[dp(14), dp(9)],
                        spacing=dp(10), size_hint_y=None, height=dp(66))
            info = BoxLayout(orientation="vertical", spacing=dp(2))
            info.add_widget(label(habit["name"], 14, TEXT, True))
            info.add_widget(label(habit["category"], 9, MUTED, True))
            card.add_widget(info)
            button = ActionButton("✓ DONE" if checked else "+ MARK",
                                  bg=MINT if checked else PANEL_2,
                                  fg=BG if checked else TEXT,
                                  size_hint_x=None, width=dp(100))
            button.bind(on_release=lambda _b, hid=habit["id"]: self.toggle(hid))
            card.add_widget(button)
            self.content.add_widget(card)
        self.content.add_widget(ActionButton("+ Add a habit", bg=PANEL_2,
                                             on_release=self.add_habit))

    def toggle(self, hid):
        self.app.store.toggle(hid, date.today().isoformat())
        self.refresh()

    def add_habit(self, *_):
        box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        field = TextInput(hint_text="Habit name", multiline=False, size_hint_y=None,
                          height=dp(46), foreground_color=rgba(TEXT),
                          background_color=rgba(PANEL_2), cursor_color=rgba(MINT))
        box.add_widget(field)
        actions = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        popup = Popup(title="Create a habit", content=box, size_hint=(.88, None),
                      height=dp(190), background_color=rgba(PANEL))
        cancel = ActionButton("Cancel", bg=PANEL_2)
        save = ActionButton("Save habit", bg=MINT, fg=BG)
        cancel.bind(on_release=popup.dismiss)
        def do_save(*_):
            name = field.text.strip()
            if name:
                self.app.store.conn.execute(
                    "INSERT INTO habits(name,category) VALUES(?,?)", (name, "CUSTOM"))
                self.app.store.conn.commit()
                popup.dismiss()
                self.refresh()
        save.bind(on_release=do_save)
        actions.add_widget(cancel); actions.add_widget(save)
        box.add_widget(actions)
        popup.open()

class JournalScreen(BaseScreen):
    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.header("Daily journal", "REFLECT. RESET. KEEP MOVING.")
        content = self.scroll_area()
        content.add_widget(label("What went well today?", 15, TEXT, True,
                                 size_hint_y=None, height=dp(30)))
        self.note = TextInput(hint_text="Write your reflection, lessons, wins and areas to improve...",
                              multiline=True, size_hint_y=None, height=dp(210),
                              padding=dp(12), foreground_color=rgba(TEXT),
                              background_color=rgba(PANEL), cursor_color=rgba(MINT),
                              hint_text_color=rgba(MUTED))
        content.add_widget(self.note)
        content.add_widget(ActionButton("Save today's reflection", bg=MINT, fg=BG,
                                        on_release=self.save))
        self.status = label("", 11, MINT)
        content.add_widget(self.status)
        self.load_note()

    def on_pre_enter(self, *_):
        self.load_note()

    def load_note(self):
        self.note.text = self.app.store.get_note(date.today().isoformat())

    def save(self, *_):
        self.app.store.save_note(date.today().isoformat(), self.note.text)
        self.status.text = "Reflection saved on this device."

class StatsScreen(BaseScreen):
    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.header("Your progress", "CONSISTENCY OVER PERFECTION")
        self.content = self.scroll_area()
        self.refresh()

    def refresh(self):
        self.content.clear_widgets()
        start = date.fromisoformat(self.app.store.setting("start_date"))
        day_no = max(1, min(90, (date.today() - start).days + 1))
        done, total = self.app.store.day_stats(date.today().isoformat())
        pct = int(done * 100 / total) if total else 0
        card = Card(orientation="vertical", padding=dp(16), spacing=dp(6),
                    size_hint_y=None, height=dp(112))
        card.add_widget(label("TODAY'S COMPLETION", 10, MUTED, True))
        card.add_widget(label(f"{pct}%", 32, MINT, True))
        card.add_widget(label(f"{done}/{total} habits completed", 11, MUTED))
        self.content.add_widget(card)
        self.content.add_widget(label("Last 7 days", 17, TEXT, True,
                                      size_hint_y=None, height=dp(28)))
        for day_name, count, maximum in self.app.store.weekly():
            row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(8))
            row.add_widget(label(day_name, 11, MUTED, True, size_hint_x=None, width=dp(42)))
            track = Card(size_hint_y=None, height=dp(12), radius=8, bg=PANEL_2)
            bar = BoxLayout(size_hint_x=(count / maximum if maximum else 0.01))
            with bar.canvas.before:
                Color(*rgba(MINT))
                bar.rect = RoundedRectangle(pos=bar.pos, size=bar.size, radius=[dp(8)])
            bar.bind(pos=lambda w, *_: setattr(w.rect, "pos", w.pos),
                     size=lambda w, *_: setattr(w.rect, "size", w.size))
            track.add_widget(bar)
            row.add_widget(track)
            row.add_widget(label(f"{count}/{maximum}", 10, TEXT,
                                 size_hint_x=None, width=dp(42)))
            self.content.add_widget(row)
        self.content.add_widget(label("Challenge milestones", 17, TEXT, True,
                                      size_hint_y=None, height=dp(35)))
        for milestone in (7, 14, 30, 45, 60, 75, 90):
            achieved = day_no >= milestone
            item = Card(orientation="horizontal", padding=[dp(12), dp(8)],
                        size_hint_y=None, height=dp(48))
            item.add_widget(label(f"Day {milestone}", 13, TEXT, True))
            item.add_widget(label("UNLOCKED" if achieved else "UPCOMING",
                                  10, MINT if achieved else MUTED, True,
                                  halign="right"))
            self.content.add_widget(item)

class SettingsScreen(BaseScreen):
    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self.header("Challenge settings", "MAKE THE PLAN YOURS")
        content = self.scroll_area()
        start = self.app.store.setting("start_date")
        card = Card(orientation="vertical", padding=dp(15), spacing=dp(8),
                    size_hint_y=None, height=dp(140))
        card.add_widget(label("Challenge start date", 14, TEXT, True))
        card.add_widget(label(start, 13, MINT, True))
        card.add_widget(label("The 90-day counter is calculated from this date.",
                              11, MUTED))
        card.add_widget(ActionButton("Start a new 90-day challenge", bg=PANEL_2,
                                     on_release=self.reset_challenge))
        content.add_widget(card)
        content.add_widget(label("Your data is stored locally on this device.",
                                 11, MUTED, size_hint_y=None, height=dp(35)))
        content.add_widget(label("Version 1.0.0 • 90 Days to Transform Yourself",
                                 10, MUTED, size_hint_y=None, height=dp(28)))

    def reset_challenge(self, *_):
        box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        box.add_widget(label("This resets the challenge start date to today. Your habit history and journal will remain saved.", 13, TEXT))
        actions = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        popup = Popup(title="Start a new challenge?", content=box,
                      size_hint=(.9, None), height=dp(220),
                      background_color=rgba(PANEL))
        no = ActionButton("Cancel", bg=PANEL_2)
        yes = ActionButton("Confirm reset", bg=DANGER)
        no.bind(on_release=popup.dismiss)
        def confirm(*_):
            self.app.store.set_setting("start_date", date.today().isoformat())
            popup.dismiss()
        yes.bind(on_release=confirm)
        actions.add_widget(no); actions.add_widget(yes)
        box.add_widget(actions)
        popup.open()

class TransformationApp(App):
    title = "90 Days to Transform Yourself"

    def build(self):
        Window.clearcolor = rgba(BG)
        self.store = Store(os.path.join(self.user_data_dir, "transformation.db"))
        self.manager = ScreenManager(transition=FadeTransition(duration=.15))
        self.screens = {
            "home": DashboardScreen(self, name="home"),
            "habits": HabitsScreen(self, name="habits"),
            "stats": StatsScreen(self, name="stats"),
            "journal": JournalScreen(self, name="journal"),
            "settings": SettingsScreen(self, name="settings"),
        }
        for screen in self.screens.values():
            self.manager.add_widget(screen)

        root = BoxLayout(orientation="vertical", spacing=0)
        root.add_widget(self.manager)
        nav = Card(orientation="horizontal", size_hint_y=None, height=dp(66),
                   padding=[dp(5), dp(7)], spacing=dp(3), radius=0, bg=PANEL)
        self.nav_buttons = {}
        items = [
            ("home", "HOME"), ("habits", "HABITS"), ("stats", "PROGRESS"),
            ("journal", "JOURNAL"), ("settings", "SETTINGS")
        ]
        for key, caption in items:
            b = Button(text=caption, background_normal="", background_down="",
                       background_color=(0, 0, 0, 0),
                       color=rgba(MINT if key == "home" else MUTED),
                       font_size=dp(9), bold=True)
            b.bind(on_release=lambda _b, k=key: self.go(k))
            nav.add_widget(b)
            self.nav_buttons[key] = b
        root.add_widget(nav)
        return root

    def go(self, screen_name):
        self.manager.current = screen_name
        for key, screen in self.screens.items():
            if key == screen_name:
                if hasattr(screen, "refresh"):
                    screen.refresh()
        for key, button in self.nav_buttons.items():
            button.color = rgba(MINT if key == screen_name else MUTED)

if __name__ == "__main__":
    TransformationApp().run()
