"""IPTV player with Xtream Codes login. Needs 64-bit VLC and: pip install python-vlc"""
import base64, json, threading, time, urllib.parse, urllib.request
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

try:
    import vlc
except (ImportError, OSError):
    vlc = None

SETTINGS = Path.home() / ".iptv_player.json"
BG, PANEL, TEXT, DIM, ACCENT = "#101418", "#1a2129", "#eef2f5", "#8a98a6", "#d08a2e"


class Player(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Couch TV")
        self.geometry("1200x700")
        self.configure(bg=BG)
        try:
            self.cfg = json.loads(SETTINGS.read_text())
        except (OSError, ValueError):
            self.cfg = {}
        self.favs = set(self.cfg.get("favs", []))
        self.cats, self.channels, self.shown = [], [], []
        self.full, self.epg_for = False, None
        self.instance = vlc.Instance("--network-caching=1500")
        self.media = self.instance.media_player_new()
        self.build_login()
        self.protocol("WM_DELETE_WINDOW", self.close)
        if self.cfg.get("password"):
            self.after(100, self.login)

    # ---------- login ----------
    def build_login(self):
        self.form = tk.Frame(self, bg=PANEL, padx=30, pady=30)
        self.form.place(relx=.5, rely=.5, anchor="center")
        self.entries = {}
        for key, label in (("server", "Server URL (http://host:port)"),
                           ("username", "Username"), ("password", "Password")):
            tk.Label(self.form, text=label, bg=PANEL, fg=DIM).pack(anchor="w")
            e = tk.Entry(self.form, width=40, font=("Segoe UI", 12),
                         show="*" if key == "password" else "")
            e.insert(0, self.cfg.get(key, ""))
            e.pack(pady=(0, 10))
            e.bind("<Return>", lambda ev: self.login())
            self.entries[key] = e
        tk.Button(self.form, text="Log in", command=self.login, bg=ACCENT,
                  fg=BG, relief="flat").pack(fill="x")
        self.note = tk.Label(self.form, bg=PANEL, fg=TEXT)
        self.note.pack(pady=(10, 0))

    def api(self, **params):
        query = {"username": self.cfg["username"], "password": self.cfg["password"], **params}
        url = f'{self.cfg["server"]}/player_api.php?{urllib.parse.urlencode(query)}'
        request = urllib.request.Request(url, headers={"User-Agent": "VLC/3.0"})
        with urllib.request.urlopen(request, timeout=60) as reply:
            return json.load(reply)

    def background(self, work, done):
        box = {}
        def run():
            try:
                box["value"] = work()
            except Exception as error:
                box["error"] = error
        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        def check():
            if thread.is_alive():
                self.after(150, check)
            else:
                done(box.get("value"), box.get("error"))
        check()

    busy = False

    def login(self):
        if self.busy:
            return
        values = {k: e.get().strip() for k, e in self.entries.items()}
        if not all(values.values()):
            self.note.config(text="Fill in all three boxes")
            return
        server = values["server"].split("/player_api.php")[0].split("/get.php")[0].rstrip("/")
        if "://" not in server:
            server = "http://" + server
        values["server"] = server
        self.cfg.update(values)
        self.note.config(text="Logging in...")
        self.busy = True

        def work():
            info = self.api()
            if str(info.get("user_info", {}).get("auth")) != "1":
                raise ValueError("Username or password was rejected")
            return (self.api(action="get_live_categories"),
                    self.api(action="get_live_streams"))

        def done(value, error):
            if error:
                self.busy = False
                # don't show the raw URL: it contains the password
                text = str(error) if isinstance(error, ValueError) else "Check the server URL"
                self.note.config(text=f"Login failed. {text}")
                return
            self.cats, self.channels = value
            self.save()
            self.form.destroy()
            self.build_tv()

        self.background(work, done)

    # ---------- TV screen ----------
    def make_list(self, parent, width):
        box = tk.Listbox(parent, width=width, bg=PANEL, fg=TEXT, selectbackground=ACCENT,
                         selectforeground=BG, borderwidth=0, highlightthickness=0,
                         activestyle="none", exportselection=False, font=("Segoe UI", 12))
        box.pack(side="left", fill="y", padx=(0, 2))
        return box

    def build_tv(self):
        self.left = tk.Frame(self, bg=BG)
        self.left.pack(side="left", fill="y")
        self.query = tk.StringVar()
        search = tk.Entry(self.left, textvariable=self.query, font=("Segoe UI", 12))
        search.pack(fill="x", pady=4)
        self.groups = self.make_list(self.left, 20)
        self.list = self.make_list(self.left, 32)
        for name in ["Favorites", "All channels"] + [c["category_name"] for c in self.cats]:
            self.groups.insert("end", name)
        self.groups.selection_set(1)

        self.right = tk.Frame(self, bg="black")
        self.right.pack(side="left", fill="both", expand=True)
        self.video = tk.Frame(self.right, bg="black", height=380)
        self.video.pack(fill="both", expand=True)
        self.info = tk.Label(self.right, bg=BG, fg=TEXT, font=("Segoe UI", 12), height=11,
                             anchor="nw", justify="left", padx=16, pady=12, wraplength=560,
                             text="Enter: play, again for full screen.  F: favorite.  "
                                  "Arrows: move.  Esc: back.")
        self.info.pack(fill="x")

        self.query.trace_add("write", lambda *a: self.refresh())
        self.groups.bind("<<ListboxSelect>>", lambda e: self.refresh())
        self.list.bind("<<ListboxSelect>>", lambda e: self.load_epg())
        self.list.bind("<Return>", lambda e: self.play())
        self.list.bind("<Double-Button-1>", lambda e: self.play())
        self.list.bind("<f>", lambda e: self.favorite())
        self.list.bind("<Left>", lambda e: self.groups.focus_set())
        self.groups.bind("<Right>", lambda e: self.list.focus_set())
        self.bind("<Escape>", lambda e: self.full and self.toggle_full())
        self.bind("<Prior>", lambda e: self.zap(-1))
        self.bind("<Next>", lambda e: self.zap(1))
        self.bind("<Up>", lambda e: self.full and self.zap(-1))
        self.bind("<Down>", lambda e: self.full and self.zap(1))

        self.update_idletasks()
        self.media.set_hwnd(self.video.winfo_id())
        self.media.video_set_key_input(False)
        self.media.video_set_mouse_input(False)
        self.refresh()
        self.list.focus_set()

    def refresh(self):
        picked = self.groups.curselection()
        index = picked[0] if picked else 1
        query = self.query.get().lower()
        items = self.channels
        if index == 0:
            items = [c for c in items if c["stream_id"] in self.favs]
        elif index > 1:
            cat = self.cats[index - 2]["category_id"]
            items = [c for c in items if c.get("category_id") == cat]
        self.shown = [c for c in items if query in str(c.get("name", "")).lower()]
        self.list.delete(0, "end")
        for c in self.shown:
            star = "★ " if c["stream_id"] in self.favs else ""
            self.list.insert("end", f'{star}{c.get("num", "")}  {c.get("name", "")}')

    def current(self):
        picked = self.list.curselection()
        return self.shown[picked[0]] if picked else None

    def select(self, i):
        self.list.selection_clear(0, "end")
        self.list.selection_set(i)
        self.list.activate(i)
        self.list.see(i)

    def play(self):
        channel = self.current()
        if not channel:
            return
        if self.epg_for == ("playing", channel["stream_id"]):
            if not self.full:
                self.toggle_full()
            return
        user, pwd = (urllib.parse.quote(self.cfg[k], safe="") for k in ("username", "password"))
        url = f'{self.cfg["server"]}/live/{user}/{pwd}/{channel["stream_id"]}.ts'
        self.media.set_media(self.instance.media_new(url))
        self.media.play()
        self.epg_for = ("playing", channel["stream_id"])
        self.title(f'Couch TV - {channel.get("name", "")}')
        self.load_epg()

    def zap(self, step):
        if self.shown:
            picked = self.list.curselection()
            self.select(((picked[0] if picked else -step) + step) % len(self.shown))
            self.play()

    def load_epg(self):
        channel = self.current()
        if not channel:
            return
        name, sid = channel.get("name", ""), channel["stream_id"]
        self.info.config(text=f"{name}\n\nLoading guide...")

        def done(value, error):
            if self.current() is not channel:
                return
            lines = [name, ""]
            for show in (value or {}).get("epg_listings", []):
                try:
                    start, stop = int(show["start_timestamp"]), int(show["stop_timestamp"])
                    title = base64.b64decode(show["title"]).decode("utf-8", "replace")
                except (KeyError, ValueError):
                    continue
                when = time.strftime("%H:%M", time.localtime(start))
                if start <= time.time() < stop:
                    done_part = int((time.time() - start) / max(stop - start, 1) * 20)
                    lines += [f"Now  {when}  {title}", "█" * done_part + "░" * (20 - done_part)]
                else:
                    lines.append(f"{when}  {title}")
            if len(lines) == 2:
                lines.append("No guide info for this channel")
            self.info.config(text="\n".join(lines))

        self.background(lambda: self.api(action="get_short_epg", stream_id=sid, limit=6), done)

    def favorite(self):
        channel = self.current()
        if channel:
            i = self.list.curselection()[0]
            self.favs ^= {channel["stream_id"]}
            self.save()
            self.refresh()
            if self.shown:
                self.select(min(i, len(self.shown) - 1))

    def toggle_full(self):
        self.full = not self.full
        if self.full:
            self.left.pack_forget()
            self.info.pack_forget()
        else:
            self.left.pack(side="left", fill="y", before=self.right)
            self.info.pack(fill="x")
        self.attributes("-fullscreen", self.full)
        self.list.focus_set()

    def save(self):
        SETTINGS.write_text(json.dumps({**self.cfg, "favs": list(self.favs)}))

    def close(self):
        self.media.stop()
        self.destroy()


class FullPlayer(Player):
    """Adds movies, series, guide grid, catch-up and recording."""
    mode, recorder, back = "live", None, None

    def build_tv(self):
        self.tabs = tk.Frame(self, bg=BG)
        self.tabs.pack(side="top", fill="x")
        for label, command in (("Live TV", lambda: self.switch("live")),
                               ("Movies", lambda: self.switch("movie")),
                               ("Series", lambda: self.switch("series")),
                               ("Guide (G)", self.guide),
                               ("Record (R)", self.record)):
            tk.Button(self.tabs, text=label, command=command, bg=PANEL, fg=TEXT,
                      relief="flat", padx=14).pack(side="left", padx=2, pady=3)
        self.rec_label = tk.Label(self.tabs, bg=BG, fg="#ff6b6b")
        self.rec_label.pack(side="right", padx=10)
        super().build_tv()
        self.live = (self.cats, self.channels)
        self.live_favs = self.favs
        self.list.bind("<g>", lambda e: self.guide())
        self.list.bind("<r>", lambda e: self.record())
        self.list.bind("<BackSpace>", lambda e: self.go_back())
        self.bind("<Escape>", lambda e: self.toggle_full() if self.full else self.go_back())
        self.bind("<Left>", lambda e: self.full and self.seek(-30000))
        self.bind("<Right>", lambda e: self.full and self.seek(30000))

    def seek(self, ms):
        if self.media.is_seekable():
            self.media.set_time(max(self.media.get_time() + ms, 0))

    def show(self, cats, items):
        self.cats, self.channels = cats, items
        self.groups.delete(0, "end")
        for name in ["Favorites", "All"] + [c["category_name"] for c in cats]:
            self.groups.insert("end", name)
        self.groups.selection_set(1)
        self.query.set("")
        self.refresh()
        self.list.focus_set()

    def switch(self, mode):
        self.mode, self.back = mode, None
        self.favs = self.live_favs if mode == "live" else set(self.cfg.get("favs_" + mode, []))
        if mode == "live":
            return self.show(*self.live)
        kind, items = ("vod", "get_vod_streams") if mode == "movie" else ("series", "get_series")

        def done(value, error):
            if error:
                self.info.config(text="Could not load that section. Try again.")
            elif self.mode == mode:
                cats, found = value
                for item in found:
                    item.setdefault("stream_id", item.get("series_id"))
                self.show(cats, found)
                self.info.config(text="Enter to open. Esc goes back.")

        self.info.config(text="Loading...")
        self.background(lambda: (self.api(action=f"get_{kind}_categories"),
                                 self.api(action=items)), done)

    def go_back(self):
        if self.back:
            cats, items = self.back
            self.back = None
            self.show(cats, items)

    def stream(self, kind, sid, ext):
        user, pwd = (urllib.parse.quote(self.cfg[k], safe="") for k in ("username", "password"))
        return f'{self.cfg["server"]}/{kind}/{user}/{pwd}/{sid}.{ext}'

    def start(self, url, title, key):
        self.media.stop()
        self.media.set_hwnd(self.video.winfo_id())
        self.media.set_media(self.instance.media_new(url, ":avcodec-hw=none"))
        self.media.play()
        self.epg_for = ("playing", key)
        self.now = (url, title)
        self.title(f"Couch TV - {title}")
        self.after(10000, lambda: self.check_stream(url, title, key))

    def check_stream(self, url, title, key):
        if getattr(self, "now", None) != (url, title) or self.epg_for != ("playing", key):
            return
        state = self.media.get_state()
        if state == vlc.State.Paused or self.media.get_time() > 0:
            return
        if "/live/" in url and url.endswith(".ts"):
            self.title("Couch TV - trying another format")
            self.start(url[:-3] + ".m3u8", title, key)
        else:
            self.info.config(text=f"{title}\n\nThis stream did not start ({state}).")

    def play(self):
        item = self.current()
        if not item:
            return
        sid, name = item["stream_id"], str(item.get("name", ""))
        if self.mode == "series" and not self.back:
            return self.open_series(sid)
        key = sid if self.mode == "live" else f"{self.mode}:{sid}"
        if self.epg_for == ("playing", key):
            if not self.full:
                self.toggle_full()
            return
        kind = {"live": "live", "movie": "movie", "series": "series"}[self.mode]
        ext = "ts" if self.mode == "live" else item.get("container_extension", "mp4")
        self.start(self.stream(kind, sid, ext), name, key)
        self.load_epg()

    def open_series(self, sid):
        def done(value, error):
            episodes = (value or {}).get("episodes") or {}
            seasons = episodes.values() if isinstance(episodes, dict) else episodes
            found = [{"stream_id": e["id"], "name": e.get("title", "Episode"),
                      "container_extension": e.get("container_extension", "mp4")}
                     for season in seasons for e in season]
            if not found:
                self.info.config(text="No episodes found")
                return
            previous = (self.cats, self.channels)
            self.show([], found)
            self.back = previous

        self.background(lambda: self.api(action="get_series_info", series_id=sid), done)

    def load_epg(self):
        if self.mode == "live":
            super().load_epg()
        elif self.current():
            self.info.config(text=str(self.current().get("name", "")))

    def record(self):
        if self.recorder:
            self.recorder.stop()
            self.recorder = None
            self.rec_label.config(text="Recording saved in Videos/CouchTV")
            return
        if not getattr(self, "now", None):
            self.rec_label.config(text="Play something first")
            return
        url, title = self.now
        folder = Path.home() / "Videos" / "CouchTV"
        folder.mkdir(parents=True, exist_ok=True)
        safe = "".join(c for c in title if c.isalnum() or c in " -_").strip() or "recording"
        target = (folder / f"{safe} {time.strftime('%Y-%m-%d %H%M%S')}.ts").as_posix()
        media = self.instance.media_new(
            url, f":sout=#standard{{access=file,mux=ts,dst='{target}'}}", ":sout-keep")
        self.recorder = self.instance.media_player_new()
        self.recorder.set_media(media)
        self.recorder.play()
        self.rec_label.config(text=f"● Recording {title} (R to stop)")

    def guide(self):
        if self.mode != "live" or not self.shown:
            return
        picked = self.list.curselection()
        first = picked[0] if picked else 0
        rows = self.shown[first:first + 10]
        win = tk.Toplevel(self)
        win.title("TV guide: Left/Right to move in time, click a show")
        win.configure(bg=BG)
        canvas = tk.Canvas(win, width=1180, height=30 + 48 * len(rows), bg=BG,
                           highlightthickness=0)
        canvas.pack()
        data = {}
        origin = [int(time.time() // 1800) * 1800 - 1800]

        def x(stamp):
            return 180 + (stamp - origin[0]) / 10800 * 1000

        def pick(channel, show):
            begin, end = int(show["start_timestamp"]), int(show["stop_timestamp"])
            sid = channel["stream_id"]
            if begin > time.time():
                return
            if end > time.time():
                self.start(self.stream("live", sid, "ts"), channel["name"], sid)
            elif str(show.get("has_archive")) == "1":
                when = show["start"]  # server's own local time
                stamp = f"{when[:10]}:{when[11:13]}-{when[14:16]}"
                url = self.catchup(sid, (end - begin) // 60, stamp)
                self.start(url, channel["name"] + " catch-up", f"catch:{sid}:{begin}")
            else:
                return
            win.destroy()

        def draw():
            canvas.delete("all")
            for i in range(6):
                t = origin[0] + i * 1800
                canvas.create_text(x(t) + 4, 14, text=time.strftime("%a %H:%M", time.localtime(t)),
                                   fill=DIM, anchor="w")
            for row, channel in enumerate(rows):
                y = 30 + row * 48
                for n, show in enumerate(data.get(channel["stream_id"], [])):
                    try:
                        a, b = int(show["start_timestamp"]), int(show["stop_timestamp"])
                        title = base64.b64decode(show["title"]).decode("utf-8", "replace")
                    except (KeyError, ValueError):
                        continue
                    left, right = max(x(a), 180), min(x(b), 1180)
                    if right - left < 2:
                        continue
                    tag = f"s{row}_{n}"
                    live = a <= time.time() < b
                    canvas.create_rectangle(left, y, right - 2, y + 44, outline="", tags=tag,
                                            fill=ACCENT if live else PANEL)
                    mark = "↺ " if b <= time.time() and str(show.get("has_archive")) == "1" else ""
                    canvas.create_text(left + 6, y + 22, anchor="w", tags=tag,
                                       fill=BG if live else TEXT,
                                       text=(mark + title)[:max(int(right - left - 12) // 8, 0)])
                    canvas.tag_bind(tag, "<Button-1>",
                                    lambda e, c=channel, s=show: pick(c, s))
                canvas.create_rectangle(0, y, 178, y + 44, fill=BG, outline="")
                canvas.create_text(6, y + 22, text=str(channel["name"])[:22], fill=TEXT, anchor="w")

        def move(step):
            origin[0] += step
            draw()

        win.bind("<Left>", lambda e: move(-3600))
        win.bind("<Right>", lambda e: move(3600))
        win.bind("<Escape>", lambda e: win.destroy())
        win.focus_set()
        draw()
        for channel in rows:
            sid = channel["stream_id"]

            def done(value, error, sid=sid):
                if win.winfo_exists():
                    data[sid] = (value or {}).get("epg_listings", [])
                    draw()

            self.background(lambda sid=sid: self.api(action="get_simple_data_table",
                                                     stream_id=sid), done)

    def catchup(self, sid, minutes, stamp):
        user, pwd = (urllib.parse.quote(self.cfg[k], safe="") for k in ("username", "password"))
        return f'{self.cfg["server"]}/timeshift/{user}/{pwd}/{minutes}/{stamp}/{sid}.ts'

    def save(self):
        if self.mode != "live":
            self.cfg["favs_" + self.mode] = list(self.favs)
        live = getattr(self, "live_favs", self.favs)
        SETTINGS.write_text(json.dumps({**self.cfg, "favs": list(live)}))

    def close(self):
        if self.recorder:
            self.recorder.stop()
        super().close()


if __name__ == "__main__":
    if vlc is None:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("VLC needed", "Install 64-bit VLC, then run: pip install python-vlc")
    else:
        FullPlayer().mainloop()
