import sys
import subprocess
import os
import ctypes
import threading
import time
import json
import random
import traceback


if not ctypes.windll.shell32.IsUserAnAdmin():
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, " ".join(sys.argv), None, 1)
    sys.exit()


def check_dep(name):
    try:
        __import__(name)
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", name])

check_dep("customtkinter")
import customtkinter as ctk
import tkinter as tk


C_BG         = "#06080D"
C_BG2        = "#090C14"
C_VOID       = "#0A0D14"
C_SIDEBAR    = "#07090E"
C_ACCENT     = "#7B2FFF"     # core purple
C_ACCENT2    = "#C44EFF"     # light purple
C_ACCENT3    = "#FF2D78"     # hot pink
C_ACCENT_DIM = "#3D1880"     # muted purple
C_CARD       = "#0D1018"
C_CARD2      = "#11141D"
C_CARD3      = "#161A25"
C_TEXT       = "#D4D8E8"
C_TEXT2      = "#A0A6BA"
C_TEXT_DIM   = "#4A5070"
C_SUCCESS    = "#00FFB2"
C_WARN       = "#FFB800"
C_BORDER     = "#1A1E2D"
C_GLOW       = "#5B1FBF30"


def hardware_move(x, y):
    ctypes.windll.user32.mouse_event(0x0001, int(x), int(y), 0, 0)


def hardware_key(vk, scan, state):
    # state: 0=down, 2=up
    ctypes.windll.user32.keybd_event(vk, scan, state, 0)




class VoidHUD(ctk.CTkToplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("VOID HUD")
        self.attributes("-topmost", True, "-alpha", 0.93)
        self.overrideredirect(True)
        self.geometry("340x64+16+16")
        self.configure(fg_color=C_VOID)
        outer = ctk.CTkFrame(self, fg_color=C_VOID, border_width=1, border_color=C_ACCENT, corner_radius=8)
        outer.pack(fill="both", expand=True)
        left = ctk.CTkFrame(outer, fg_color="transparent", width=18)
        left.pack(side="left", fill="y")
        self.accent_bar = ctk.CTkFrame(left, width=4, height=40, fg_color=C_ACCENT, corner_radius=2)
        self.accent_bar.pack(padx=(7,0), pady=12)
        inner = ctk.CTkFrame(outer, fg_color="transparent")
        inner.pack(side="left", fill="both", expand=True, padx=6, pady=8)
        self.title_lbl = ctk.CTkLabel(inner, text="Void Assistant",
            font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=C_TEXT, anchor="w")
        self.title_lbl.pack(anchor="w")
        self.op_lbl = ctk.CTkLabel(inner, text="No operator selected",
            font=ctk.CTkFont("Segoe UI", 11), text_color=C_TEXT_DIM, anchor="w")
        self.op_lbl.pack(anchor="w")



class VoidMacro:
    def __init__(self, root):
        self.root = root
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        w, h = 1200, 800
        self.root.title("VOID")
        self.root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")
        self.root.configure(fg_color=C_BG)
        self.root.overrideredirect(True) 
        self.root.minsize(960, 640)

       
        self.root.update_idletasks()
        try:
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            pref = ctypes.c_int(2)  
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref))
        except: pass

       
        self._fade_in_alpha = 0.0
        self.root.attributes("-alpha", 0.0)
        self.root.after(50, self._fade_in)

        
        self._drag_x = 0
        self._drag_y = 0

        self.active = False
        self.ui_vis = True
        self.hipfire = False
        self.crouch_spam = False
        self.lean_spam = False
        self.is_shooting = False
        self._closing = False

        # Cache Scan Codes
        self.SCAN_C = ctypes.windll.user32.MapVirtualKeyW(0x43, 0)
        self.SCAN_Q = ctypes.windll.user32.MapVirtualKeyW(0x51, 0)
        self.SCAN_E = ctypes.windll.user32.MapVirtualKeyW(0x45, 0)

        self.config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "void_config.json")
        self.settings = {"active_op": "None", "operators": {}, "crouch_spam": False, "lean_spam": False}
        self._cur_v = 15
        self._cur_h = 0
        self._cur_d = 10
        self.op_stat_labels = {}
        self._load_config()

        self._build_ui()

    
        op_name = self.settings.get("active_op", "None")
        if op_name != "None":
            cfg = self.settings.get("operators", {}).get(op_name)
            if cfg:
                default_op = {"v": 15, "h": 0, "d": 10}
                for o in self._attackers() + self._defenders():
                    if o["name"].lower() == op_name.lower():
                        default_op = o
                        break
                
                v = cfg.get("v", default_op["v"])
                h = cfg.get("h", default_op["h"])
                d = cfg.get("d", default_op["d"])
                
                self.v_sl.set(v); self.v_lbl.configure(text=str(int(v)))
                self.h_sl.set(h); self.h_lbl.configure(text=str(int(h)))
                self.d_sl.set(d); self.d_lbl.configure(text=str(int(d)))

        
        self.root.protocol("WM_DELETE_WINDOW", self._start_outro)

        
        self.root.after(300, self._create_hud)

        threading.Thread(target=self._macro_loop, daemon=True).start()
        threading.Thread(target=self._hotkey_loop, daemon=True).start()
        threading.Thread(target=self._pulse_loop, daemon=True).start()
        threading.Thread(target=self._crouch_loop, daemon=True).start()
        threading.Thread(target=self._lean_loop, daemon=True).start()

    def _fade_in(self):
        self._fade_in_alpha = min(1.0, self._fade_in_alpha + 0.06)
        self.root.attributes("-alpha", self._fade_in_alpha)
        if self._fade_in_alpha < 1.0:
            self.root.after(20, self._fade_in)

    def _start_outro(self):
        if self._closing:
            return
        self._closing = True
        self._save_to_disk()
        self._final_quit()

    def _final_quit(self):
        try:
            self.root.destroy()
        except:
            pass

    def _create_hud(self):
        self.hud = VoidHUD(self.root)
        self.hud.withdraw()

    def _drag_start(self, event):
        self._drag_x = event.x
        self._drag_y = event.y

    def _drag_move(self, event):
        x = self.root.winfo_x() + (event.x - self._drag_x)
        y = self.root.winfo_y() + (event.y - self._drag_y)
        self.root.geometry(f"+{x}+{y}")

    
    def _build_ui(self):
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        
        title_bar = ctk.CTkFrame(self.root, height=36, fg_color=C_SIDEBAR, corner_radius=0)
        title_bar.grid(row=0, column=0, sticky="ew")
        title_bar.grid_propagate(False)
        title_bar.grid_columnconfigure(1, weight=1)

        
        drag_lbl = ctk.CTkLabel(title_bar, text="  Void",
            font=ctk.CTkFont("Segoe UI", 11, "bold"), text_color=C_TEXT_DIM, anchor="w")
        drag_lbl.grid(row=0, column=0, sticky="w", padx=(8, 0), pady=4)
        drag_lbl.bind("<Button-1>", self._drag_start)
        drag_lbl.bind("<B1-Motion>", self._drag_move)
        title_bar.bind("<Button-1>", self._drag_start)
        title_bar.bind("<B1-Motion>", self._drag_move)

        btn_frame = ctk.CTkFrame(title_bar, fg_color="transparent")
        btn_frame.grid(row=0, column=2, sticky="e", padx=6, pady=4)
        ctk.CTkButton(btn_frame, text="—", width=36, height=24,
            fg_color="transparent", hover_color=C_CARD2,
            font=ctk.CTkFont("Segoe UI", 12), text_color=C_TEXT_DIM,
            corner_radius=4, command=lambda: self.root.iconify()
        ).pack(side="left", padx=2)
        ctk.CTkButton(btn_frame, text="✕", width=36, height=24,
            fg_color="transparent", hover_color=C_ACCENT3,
            font=ctk.CTkFont("Segoe UI", 11), text_color=C_TEXT_DIM,
            corner_radius=4, command=self._start_outro
        ).pack(side="left", padx=2)

        # ── BODY ──
        body = ctk.CTkFrame(self.root, fg_color="transparent", corner_radius=0)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        # ── TOP BAR (Nav & Logo) ──
        top_bar = ctk.CTkFrame(body, height=56, fg_color=C_SIDEBAR, corner_radius=0)
        top_bar.grid(row=0, column=0, sticky="ew")
        top_bar.pack_propagate(False)
        ctk.CTkFrame(body, height=1, fg_color=C_BORDER).grid(row=0, column=0, sticky="esw") # bottom border

        # Logo
        logo_area = ctk.CTkFrame(top_bar, fg_color="transparent")
        logo_area.pack(side="left", padx=(24, 40), fill="y")
        ctk.CTkLabel(logo_area, text="VOID", font=ctk.CTkFont("Consolas", 24, "bold"), text_color=C_ACCENT).pack(side="left")
        ctk.CTkLabel(logo_area, text="  Assistant", font=ctk.CTkFont("Segoe UI", 12), text_color=C_TEXT_DIM).pack(side="left", pady=(4,0))

        # Horizontal Nav Tabs
        nav_area = ctk.CTkFrame(top_bar, fg_color="transparent")
        nav_area.pack(side="left", fill="y", pady=6)
        self.nav_btns = {}
        for name, label in [("roster", "Operators"), ("engine", "Configuration"), ("settings", "Settings")]:
            self.nav_btns[name] = self._make_nav(nav_area, name, label)

        # ── MAIN CONTENT AREA ──
        self.container = ctk.CTkFrame(body, fg_color=C_BG2, corner_radius=0)
        self.container.grid(row=1, column=0, sticky="nsew")
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_rowconfigure(0, weight=1)

        # ── BOTTOM BAR (GUI / Instructions / Status) ──
        bot_bar = ctk.CTkFrame(body, height=48, fg_color=C_SIDEBAR, corner_radius=0)
        bot_bar.grid(row=2, column=0, sticky="ew")
        bot_bar.pack_propagate(False)
        ctk.CTkFrame(body, height=1, fg_color=C_BORDER).grid(row=2, column=0, sticky="enw") # top border

        # How to Use / Instructions Area
        inst_area = ctk.CTkFrame(bot_bar, fg_color="transparent")
        inst_area.pack(side="left", padx=24, fill="both", expand=True)
        ctk.CTkLabel(inst_area, text="Instructions:", font=ctk.CTkFont("Segoe UI", 11, "bold"), text_color=C_TEXT).pack(side="left")
        ctk.CTkLabel(inst_area, text="  1. Select Operator   2. Adjust Pull   3. Toggle with HOME   4. Aim (RMB + LMB) to activate", 
            font=ctk.CTkFont("Segoe UI", 11), text_color=C_TEXT_DIM).pack(side="left")

        # Status Area
        stat_area = ctk.CTkFrame(bot_bar, fg_color="transparent")
        stat_area.pack(side="right", padx=(0, 24))
        self.status_dot = ctk.CTkLabel(stat_area, text="⬤", font=ctk.CTkFont(size=12), text_color=C_ACCENT3)
        self.status_dot.pack(side="left", padx=6)
        self.status_lbl = ctk.CTkLabel(stat_area, text="Standby", font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=C_TEXT)
        self.status_lbl.pack(side="left")
        
        self.pages = {}
        for name in ("roster", "engine", "settings"):
            if name in ("engine", "settings"):
                self.pages[name] = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
            else:
                self.pages[name] = ctk.CTkFrame(self.container, fg_color="transparent")

        self._build_roster()
        self._build_engine()
        self._build_settings()
        self._switch_page("roster")

    def _make_nav(self, parent, name, label):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.pack(side="left", padx=8, fill="y")
        btn = ctk.CTkButton(f, text=label, height=36,
            fg_color="transparent", hover_color=C_CARD2,
            font=ctk.CTkFont("Segoe UI", 13, "bold"),
            text_color=C_TEXT_DIM, corner_radius=6,
            command=lambda n=name: self._switch_page(n))
        btn.pack(side="top", pady=(4,2))
        ind = ctk.CTkFrame(f, height=3, fg_color="transparent", corner_radius=2)
        ind.pack(side="bottom", fill="x", padx=16, pady=(0,4))
        return {"btn": btn, "ind": ind}

    def _switch_page(self, name):
        for k, v in self.nav_btns.items():
            act = (k == name)
            v["btn"].configure(
                text_color=C_ACCENT if act else C_TEXT_DIM,
                fg_color=C_CARD2 if act else "transparent"
            )
            v["ind"].configure(fg_color=C_ACCENT if act else "transparent")
        for pn, pf in self.pages.items():
            if pn == name:
                pf.grid(row=0, column=0, sticky="nsew", padx=30, pady=26)
            else:
                pf.grid_forget()

    # ══════════════════════════════════════
    #  ROSTER PAGE
    # ══════════════════════════════════════
    def _build_roster(self):
        p = self.pages["roster"]
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(2, weight=1)

        # page header with decorative line
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        title_col = ctk.CTkFrame(hdr, fg_color="transparent")
        title_col.pack(side="left")
        ctk.CTkLabel(title_col, text="Operators", font=ctk.CTkFont("Segoe UI", 24, "bold"), text_color=C_TEXT).pack(anchor="w")
        ctk.CTkLabel(title_col, text="Select an operator to load their profile", font=ctk.CTkFont("Segoe UI", 12), text_color=C_TEXT_DIM).pack(anchor="w")

        # active operator banner
        self.roster_banner = ctk.CTkFrame(p, fg_color=C_CARD, corner_radius=10, border_width=1, border_color=C_ACCENT_DIM, height=50)
        self.roster_banner.grid(row=1, column=0, sticky="ew", pady=(8, 12))
        self.roster_banner.grid_propagate(False)
        self.roster_banner.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.roster_banner, text="  Current:", font=ctk.CTkFont("Segoe UI", 12),
            text_color=C_TEXT_DIM).grid(row=0, column=0, padx=(14, 4), sticky="w", pady=10)
        self.banner_op = ctk.CTkLabel(self.roster_banner, text=self.settings["active_op"].capitalize(),
            font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_ACCENT)
        self.banner_op.grid(row=0, column=1, sticky="w", pady=10)

        # tabview
        tv = ctk.CTkTabview(p, fg_color=C_CARD,
            segmented_button_fg_color=C_CARD2,
            segmented_button_selected_color=C_ACCENT,
            segmented_button_selected_hover_color=C_ACCENT2,
            segmented_button_unselected_color=C_CARD2,
            segmented_button_unselected_hover_color="#1A1D28",
            text_color=C_TEXT,
            border_width=1, border_color=C_BORDER, corner_radius=12)
        tv.grid(row=2, column=0, sticky="nsew")
        tv.add("Attackers")
        tv.add("Defenders")
        self._op_list(tv.tab("Attackers"), self._attackers(), "#1A0A2E")
        self._op_list(tv.tab("Defenders"), self._defenders(), "#0A1A2E")

    def _op_list(self, parent, ops, hover_tint):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(1, weight=1)

        # search bar with icon styling
        search_frame = ctk.CTkFrame(parent, fg_color=C_BG, corner_radius=8, border_width=1, border_color=C_BORDER)
        search_frame.grid(row=0, column=0, sticky="ew", padx=16, pady=(10, 6))
        
        if not hasattr(self, "_search_vars"): self._search_vars = []
        sv = ctk.StringVar()
        self._search_vars.append(sv)
        
        ctk.CTkEntry(search_frame, placeholder_text="  Search...",
            textvariable=sv, height=38, fg_color="transparent", border_width=0,
            text_color=C_TEXT, font=ctk.CTkFont("Segoe UI", 12)
        ).pack(fill="x", padx=8)

        scl = ctk.CTkScrollableFrame(parent, fg_color="transparent",
            scrollbar_button_color=C_ACCENT_DIM, scrollbar_button_hover_color=C_ACCENT)
        scl.grid(row=1, column=0, sticky="nsew", padx=12, pady=(4, 12))
        scl.grid_columnconfigure(0, weight=1)

        items = []
        for op in ops:
            # card for each operator
            card = ctk.CTkFrame(scl, fg_color=C_CARD2, corner_radius=10,
                border_width=1, border_color=C_BORDER, height=56)
            card.pack(fill="x", pady=3)
            card.pack_propagate(False)

            # accent strip
            strip = ctk.CTkFrame(card, width=3, fg_color=C_ACCENT_DIM, corner_radius=2)
            strip.pack(side="left", fill="y", padx=(8, 0), pady=10)

            # operator name button
            btn = ctk.CTkButton(card, text=f"  {op['name']}",
                fg_color="transparent", hover_color=hover_tint,
                anchor="w", font=ctk.CTkFont("Segoe UI", 13, "bold"),
                text_color=C_TEXT, height=48, corner_radius=6,
                command=lambda o=op, s=strip, c=card: self._apply_op(o, s, c))
            btn.pack(side="left", fill="x", expand=True, padx=4)

            # stats label (single widget instead of 6)
            saved_cfg = self.settings.get("operators", {}).get(op["name"], {})
            v = saved_cfg.get("v", op["v"])
            h = saved_cfg.get("h", op["h"])
            d = saved_cfg.get("d", op["d"])
            lbl = ctk.CTkLabel(card, text=f"V:{v}  H:{h:+d}  D:{d}ms",
                font=ctk.CTkFont("Consolas", 9, "bold"), text_color=C_TEXT_DIM)
            lbl.pack(side="right", padx=12)
            self.op_stat_labels[op["name"]] = lbl

            items.append((card, op["name"].lower(), strip))

        def filt(*_):
            q = sv.get().lower()
            for c, n, s in items:
                c.pack(fill="x", pady=3) if q in n else c.pack_forget()
        sv.trace_add("write", filt)

    # ══════════════════════════════════════
    #  ENGINE PAGE
    # ══════════════════════════════════════
    def _build_engine(self):
        p = self.pages["engine"]
        p.grid_columnconfigure(0, weight=1)

        # header
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        tc = ctk.CTkFrame(hdr, fg_color="transparent")
        tc.pack(side="left")
        ctk.CTkLabel(tc, text="Configuration", font=ctk.CTkFont("Segoe UI", 24, "bold"), text_color=C_TEXT).pack(anchor="w")
        self.eng_lbl = ctk.CTkLabel(tc, text=f"Profile  •  {self.settings['active_op'].capitalize()}",
            font=ctk.CTkFont("Segoe UI", 12), text_color=C_ACCENT)
        self.eng_lbl.pack(anchor="w")

        # sliders card
        card = ctk.CTkFrame(p, fg_color=C_CARD, corner_radius=14, border_width=1, border_color=C_BORDER)
        card.grid(row=1, column=0, sticky="ew", pady=(14, 10))
        card.grid_columnconfigure(0, weight=1)

        # card header
        ch = ctk.CTkFrame(card, fg_color=C_CARD2, corner_radius=0)
        ch.grid(row=0, column=0, sticky="ew")
        ctk.CTkLabel(ch, text="  Recoil Adjustments", font=ctk.CTkFont("Segoe UI", 11, "bold"),
            text_color=C_TEXT_DIM).pack(anchor="w", padx=20, pady=10)

        self.v_sl, self.v_lbl = self._slider(card, "Vertical Pull", "Primary downward compensation",
            "", 0, 100, 15, 1, "_cur_v")
        self.h_sl, self.h_lbl = self._slider(card, "Horizontal Bias", "Left/right drift correction",
            "", -50, 50, 0, 2, "_cur_h")
        self.d_sl, self.d_lbl = self._slider(card, "Polling Rate", "Delay between steps (ms)",
            "", 1, 150, 10, 3, "_cur_d")

        # toggles card
        tcard = ctk.CTkFrame(p, fg_color=C_CARD, corner_radius=14, border_width=1, border_color=C_BORDER)
        tcard.grid(row=2, column=0, sticky="ew", pady=(0, 14))

        tch = ctk.CTkFrame(tcard, fg_color=C_CARD2, corner_radius=0)
        tch.pack(fill="x")
        ctk.CTkLabel(tch, text="  Behavior Features", font=ctk.CTkFont("Segoe UI", 11, "bold"),
            text_color=C_TEXT_DIM).pack(anchor="w", padx=20, pady=10)

        hfr = ctk.CTkFrame(tcard, fg_color="transparent")
        hfr.pack(fill="x", padx=24, pady=14)
        hf_info = ctk.CTkFrame(hfr, fg_color="transparent")
        hf_info.pack(side="left")
        ctk.CTkLabel(hf_info, text="Hip-fire Mode", font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT).pack(anchor="w")
        ctk.CTkLabel(hf_info, text="Apply compensation without aiming down sights",
            font=ctk.CTkFont("Segoe UI", 11), text_color=C_TEXT_DIM).pack(anchor="w")
        self.hf_sw = ctk.CTkSwitch(hfr, text="", onvalue=True, offvalue=False,
            progress_color=C_ACCENT, button_color=C_ACCENT2,
            button_hover_color="#E070FF", width=50, command=self._toggle_hf)
        self.hf_sw.pack(side="right", padx=10)
        if self.hipfire: self.hf_sw.select()
        else: self.hf_sw.deselect()

        # Crouch Spam toggle
        csfr = ctk.CTkFrame(tcard, fg_color="transparent")
        csfr.pack(fill="x", padx=24, pady=(0, 14))
        cs_info = ctk.CTkFrame(csfr, fg_color="transparent")
        cs_info.pack(side="left")
        ctk.CTkLabel(cs_info, text="Crouch Spam", font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT).pack(anchor="w")
        ctk.CTkLabel(cs_info, text="Rapidly spam 'C' while shooting",
            font=ctk.CTkFont("Segoe UI", 11), text_color=C_TEXT_DIM).pack(anchor="w")
        self.cs_sw = ctk.CTkSwitch(csfr, text="", onvalue=True, offvalue=False,
            progress_color=C_ACCENT, button_color=C_ACCENT2,
            button_hover_color="#E070FF", width=50, command=self._toggle_cs)
        self.cs_sw.pack(side="right", padx=10)
        if self.crouch_spam: self.cs_sw.select()
        else: self.cs_sw.deselect()

        # Lean Spam toggle
        lsfr = ctk.CTkFrame(tcard, fg_color="transparent")
        lsfr.pack(fill="x", padx=24, pady=(0, 14))
        ls_info = ctk.CTkFrame(lsfr, fg_color="transparent")
        ls_info.pack(side="left")
        ctk.CTkLabel(ls_info, text="Lean Spam", font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT).pack(anchor="w")
        ctk.CTkLabel(ls_info, text="Jitter Q/E rapidly while shooting",
            font=ctk.CTkFont("Segoe UI", 11), text_color=C_TEXT_DIM).pack(anchor="w")
        self.ls_sw = ctk.CTkSwitch(lsfr, text="", onvalue=True, offvalue=False,
            progress_color=C_ACCENT, button_color=C_ACCENT2,
            button_hover_color="#E070FF", width=50, command=self._toggle_ls)
        self.ls_sw.pack(side="right", padx=10)
        if self.lean_spam: self.ls_sw.select()
        else: self.ls_sw.deselect()

        # The _save button is removed because the system now auto-saves on slider change!

    def _on_slider_change(self, v, lbl, var_name):
        val = int(float(v))
        lbl.configure(text=str(val))
        setattr(self, var_name, val)
        
        n = self.settings.get("active_op", "None")
        if n != "None":
            if n not in self.settings["operators"]:
                self.settings["operators"][n] = {}
            k = var_name.replace("_cur_", "")
            self.settings["operators"][n][k] = val
            
            if n in self.op_stat_labels:
                v_ = self._cur_v
                h_ = self._cur_h
                d_ = self._cur_d
                self.op_stat_labels[n].configure(text=f"V:{v_}  H:{h_:+d}  D:{d_}ms")

    def _slider(self, parent, title, subtitle, hint, frm, to, default, row, var_name):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=0, sticky="ew", padx=24, pady=(14, 6))
        f.grid_columnconfigure(1, weight=1)

        # title row
        ctk.CTkLabel(f, text=title, font=ctk.CTkFont("Segoe UI", 13, "bold"),
            text_color=C_TEXT, anchor="w", width=220).grid(row=0, column=0, sticky="w")
        vlbl = ctk.CTkLabel(f, text=str(default), font=ctk.CTkFont("Consolas", 16, "bold"),
            text_color=C_ACCENT, anchor="e", width=70)
        vlbl.grid(row=0, column=2, sticky="e")

        # subtitle
        ctk.CTkLabel(f, text=subtitle, font=ctk.CTkFont("Segoe UI", 10),
            text_color=C_TEXT_DIM, anchor="w").grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 2))

        # slider with track styling
        sl = ctk.CTkSlider(f, from_=frm, to=to,
            button_color=C_ACCENT, progress_color=C_ACCENT,
            button_hover_color=C_ACCENT2,
            fg_color=C_CARD3, height=14, corner_radius=7, border_width=0)
        sl.set(default)
        sl.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(4, 0))
        sl.configure(command=lambda v, l=vlbl, vn=var_name: self._on_slider_change(v, l, vn))

        # range labels
        range_f = ctk.CTkFrame(f, fg_color="transparent")
        range_f.grid(row=3, column=0, columnspan=3, sticky="ew")
        ctk.CTkLabel(range_f, text=str(frm), font=ctk.CTkFont("Consolas", 8), text_color="#2A2D40").pack(side="left")
        ctk.CTkLabel(range_f, text=str(to), font=ctk.CTkFont("Consolas", 8), text_color="#2A2D40").pack(side="right")

        # divider
        ctk.CTkFrame(f, height=1, fg_color=C_BORDER).grid(row=4, column=0, columnspan=3, sticky="ew", pady=(10, 0))

        return sl, vlbl

    # ══════════════════════════════════════
    #  SETTINGS PAGE
    # ══════════════════════════════════════
    def _build_settings(self):
        p = self.pages["settings"]
        p.grid_columnconfigure(0, weight=1)

        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        tc = ctk.CTkFrame(hdr, fg_color="transparent")
        tc.pack(side="left")
        ctk.CTkLabel(tc, text="Settings", font=ctk.CTkFont("Segoe UI", 24, "bold"), text_color=C_TEXT).pack(anchor="w")
        ctk.CTkLabel(tc, text="Manage configuration & data", font=ctk.CTkFont("Segoe UI", 12), text_color=C_TEXT_DIM).pack(anchor="w")

        # info card
        card = ctk.CTkFrame(p, fg_color=C_CARD, corner_radius=14, border_width=1, border_color=C_BORDER)
        card.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        ch = ctk.CTkFrame(card, fg_color=C_CARD2, corner_radius=0)
        ch.pack(fill="x")
        ctk.CTkLabel(ch, text="  Application Info", font=ctk.CTkFont("Segoe UI", 11, "bold"),
            text_color=C_TEXT_DIM).pack(anchor="w", padx=20, pady=10)

        rows = [
            ("App Name", "Void Assistant", C_ACCENT),
            ("Version",  "4.0",           C_TEXT),
            ("Build",    "Stable",        C_SUCCESS),
            ("Game",     "Rainbow Six",   C_TEXT),
            ("Input",    "WinAPI",        C_TEXT2),
        ]
        for key, val, vc in rows:
            rf = ctk.CTkFrame(card, fg_color="transparent")
            rf.pack(fill="x", padx=24, pady=6)
            ctk.CTkLabel(rf, text=key, font=ctk.CTkFont("Segoe UI", 11),
                text_color=C_TEXT_DIM, width=140, anchor="w").pack(side="left")
            ctk.CTkLabel(rf, text=val, font=ctk.CTkFont("Segoe UI", 12, "bold"),
                text_color=vc).pack(side="left")

        # keybinds card
        kcard = ctk.CTkFrame(p, fg_color=C_CARD, corner_radius=14, border_width=1, border_color=C_BORDER)
        kcard.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        kch = ctk.CTkFrame(kcard, fg_color=C_CARD2, corner_radius=0)
        kch.pack(fill="x")
        ctk.CTkLabel(kch, text="  Hotkeys", font=ctk.CTkFont("Segoe UI", 11, "bold"),
            text_color=C_TEXT_DIM).pack(anchor="w", padx=20, pady=10)

        for key, desc, vc in [
            ("HOME",  "Toggle assist ON / OFF", C_SUCCESS),
            ("INSERT","Hide or show the UI",          C_WARN),
            ("LMB + RMB", "Activate while aiming", C_ACCENT),
        ]:
            rf = ctk.CTkFrame(kcard, fg_color="transparent")
            rf.pack(fill="x", padx=24, pady=5)
            ctk.CTkLabel(rf, text=f" {key} ", font=ctk.CTkFont("Segoe UI", 10, "bold"),
                text_color=C_BG, fg_color=vc, corner_radius=4).pack(side="left")
            ctk.CTkLabel(rf, text=f"   {desc}", font=ctk.CTkFont("Segoe UI", 11),
                text_color=C_TEXT2).pack(side="left")

        # data reset (changed red/pink #3A0020 to standard purple theme)
        dcard = ctk.CTkFrame(p, fg_color=C_CARD, corner_radius=14, border_width=1, border_color=C_BORDER)
        dcard.grid(row=3, column=0, sticky="ew", pady=(6, 0))
        dch = ctk.CTkFrame(dcard, fg_color=C_CARD2, corner_radius=0)
        dch.pack(fill="x")
        ctk.CTkLabel(dch, text="  Data Management", font=ctk.CTkFont("Segoe UI", 11, "bold"),
            text_color=C_TEXT_DIM).pack(anchor="w", padx=20, pady=10)

        df = ctk.CTkFrame(dcard, fg_color="transparent")
        df.pack(fill="x", padx=24, pady=14)
        di = ctk.CTkFrame(df, fg_color="transparent")
        di.pack(side="left")
        ctk.CTkLabel(di, text="Factory Reset", font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT).pack(anchor="w")
        ctk.CTkLabel(di, text="Deletes all configured operator profiles",
            font=ctk.CTkFont("Segoe UI", 11), text_color=C_TEXT_DIM).pack(anchor="w")
        ctk.CTkButton(df, text="Reset", width=100, height=36,
            fg_color=C_ACCENT_DIM, hover_color=C_ACCENT, text_color=C_BG,
            font=ctk.CTkFont("Segoe UI", 12, "bold"), corner_radius=8,
            border_width=0, command=self._clear).pack(side="right")

    # ══════════════════════════════════════
    #  LOGIC
    # ══════════════════════════════════════
    def _apply_op(self, op, strip, card):
        n = op["name"]
        self.settings["active_op"] = n
        if hasattr(self, "banner_op") and self.banner_op.winfo_exists():
            self.banner_op.configure(text=n.capitalize())
        if hasattr(self, "eng_lbl") and self.eng_lbl.winfo_exists():
            self.eng_lbl.configure(text=f"Profile  •  {n.capitalize()}")

        saved_cfg = self.settings.get("operators", {}).get(n, {})
        self._cur_v = saved_cfg.get("v", op["v"])
        self._cur_h = saved_cfg.get("h", op["h"])
        self._cur_d = saved_cfg.get("d", op["d"])
        self.v_sl.set(self._cur_v); self.v_lbl.configure(text=str(int(self._cur_v)))
        self.h_sl.set(self._cur_h); self.h_lbl.configure(text=str(int(self._cur_h)))
        self.d_sl.set(self._cur_d); self.d_lbl.configure(text=str(int(self._cur_d)))
        self._update_hud()

        # flash the strip & card border on selection
        strip.configure(fg_color=C_ACCENT)
        card.configure(border_color=C_ACCENT)
        def _rst():
            time.sleep(0.6)
            try:
                strip.configure(fg_color=C_ACCENT_DIM)
                card.configure(border_color=C_BORDER)
            except: pass
        threading.Thread(target=_rst, daemon=True).start()

    def _toggle_hf(self):
        self.hipfire = self.hf_sw.get()

    def _toggle_cs(self):
        self.crouch_spam = self.cs_sw.get()
        self.settings["crouch_spam"] = self.crouch_spam

    def _toggle_ls(self):
        self.lean_spam = self.ls_sw.get()
        self.settings["lean_spam"] = self.lean_spam

    def _macro_loop(self):
        while True:
            if self.active:
                lmb = (ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000) != 0
                rmb = (ctypes.windll.user32.GetAsyncKeyState(0x02) & 0x8000) != 0
                shooting = lmb and (rmb or self.hipfire)
                self.is_shooting = shooting
                
                if shooting:
                    hardware_move(self._cur_h + random.randint(-1, 1),
                                  self._cur_v + random.randint(-1, 1))
                    time.sleep(self._cur_d / 1000.0)
                else:
                    time.sleep(0.01)
            else:
                self.is_shooting = False
                time.sleep(0.02)

    def _crouch_loop(self):
        cs_state = False
        while True:
            if self.active and self.crouch_spam:
                if self.is_shooting:
                    cs_state = not cs_state
                    hardware_key(0x43, self.SCAN_C, 0 if cs_state else 2)
                    time.sleep(0.07)
                else:
                    if cs_state:
                        hardware_key(0x43, self.SCAN_C, 2)
                        cs_state = False
                    time.sleep(0.02)
            else:
                if cs_state:
                    hardware_key(0x43, self.SCAN_C, 2)
                    cs_state = False
                time.sleep(0.05)

    def _lean_loop(self):
        ls_side = 0   # current active side (1=Q, 2=E)
        tap_side = 1  # side to use for the next tap
        press_start = 0
        
        while True:
            if self.active and self.lean_spam:
                if self.is_shooting:
                    if press_start == 0:
                        press_start = time.time()
                    
                    # Check if we've held long enough for "Automatic" mode
                    if time.time() - press_start > 0.22:
                        # AUTOMATIC: Start the Jitter Spam
                        if ls_side == 1:
                            hardware_key(0x51, self.SCAN_Q, 2) # Q up
                            hardware_key(0x45, self.SCAN_E, 0) # E down
                            ls_side = 2
                        else:
                            hardware_key(0x45, self.SCAN_E, 2) # E up
                            hardware_key(0x51, self.SCAN_Q, 0) # Q down
                            ls_side = 1
                        time.sleep(0.18)
                    else:
                        # TAP/SNAP: Hold one side only for the initial peek
                        if ls_side == 0:
                            ls_side = tap_side
                            vk = 0x51 if ls_side == 1 else 0x45
                            sc = self.SCAN_Q if ls_side == 1 else self.SCAN_E
                            hardware_key(vk, sc, 0) # Key Down
                        time.sleep(0.01)
                else:
                    # RESET: Release keys when shooting stops
                    if ls_side != 0:
                        hardware_key(0x51, self.SCAN_Q, 2) # Q up
                        hardware_key(0x45, self.SCAN_E, 2) # E up
                        # Switch the "start side" for the next time you shoot
                        tap_side = 2 if ls_side == 1 else 1
                        ls_side = 0
                    press_start = 0
                    time.sleep(0.02)
            else:
                if ls_side != 0:
                    hardware_key(0x51, self.SCAN_Q, 2)
                    hardware_key(0x45, self.SCAN_E, 2)
                    ls_side = 0
                time.sleep(0.05)

    def _hotkey_loop(self):
        lh = li = False
        while True:
            h = (ctypes.windll.user32.GetAsyncKeyState(0x24) & 0x8000) != 0
            i = (ctypes.windll.user32.GetAsyncKeyState(0x2D) & 0x8000) != 0
            if h and not lh:
                self.active = not self.active
                self._update_hud()
            if i and not li:
                self.ui_vis = not self.ui_vis
                if self.ui_vis:
                    self.root.deiconify()
                    try: self.hud.withdraw()
                    except: pass
                else:
                    self.root.withdraw()
                    try: self.hud.deiconify()
                    except: pass
            lh, li = h, i
            time.sleep(0.01)

    def _pulse_loop(self):
        while True:
            try:
                if self.active:
                    if hasattr(self, "status_lbl") and self.status_lbl.winfo_exists():
                        self.status_lbl.configure(text="Active", text_color=C_SUCCESS)
                    for col in [C_SUCCESS, "#00CC8E"]:
                        if hasattr(self, "status_dot") and self.status_dot.winfo_exists():
                            self.status_dot.configure(text_color=col)
                        time.sleep(0.3)
                else:
                    if hasattr(self, "status_dot") and self.status_dot.winfo_exists():
                        self.status_dot.configure(text_color=C_ACCENT3)
                    if hasattr(self, "status_lbl") and self.status_lbl.winfo_exists():
                        self.status_lbl.configure(text="Standby", text_color=C_TEXT)
                    time.sleep(0.5)
            except:
                break

    def _update_hud(self):
        try:
            s = "Active" if self.active else "Standby"
            col = C_SUCCESS if self.active else C_ACCENT3
            op = self.settings["active_op"]
            self.hud.title_lbl.configure(text=f"Void Assistant  •  {s}")
            self.hud.op_lbl.configure(text=op.capitalize(), text_color=col)
            self.hud.accent_bar.configure(fg_color=col)
        except:
            pass

    def _save_to_disk(self):
        try:
            with open(self.config_path, "w") as f:
                json.dump(self.settings, f, indent=4)
        except: pass

    def _load_config(self):
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path) as f:
                    self.settings.update(json.load(f))
                self.crouch_spam = self.settings.get("crouch_spam", False)
                self.lean_spam = self.settings.get("lean_spam", False)
            except:
                pass

    def _clear(self):
        self.settings["operators"] = {}
        self.settings["active_op"] = "None"
        if hasattr(self, "eng_lbl") and self.eng_lbl.winfo_exists():
            self.eng_lbl.configure(text="Profile  •  None")
        if hasattr(self, "banner_op") and self.banner_op.winfo_exists():
            self.banner_op.configure(text="None")
        if os.path.exists(self.config_path):
            os.remove(self.config_path)
            
        all_ops = self._attackers() + self._defenders()
        for op in all_ops:
            n = op["name"]
            if n in self.op_stat_labels:
                self.op_stat_labels[n].configure(text=f"V:{op['v']}  H:{op['h']:+d}  D:{op['d']}ms")

    # ══════════════════════════════════════
    #  OPERATOR DATA
    # ══════════════════════════════════════
    def _attackers(self):
        return [
            {"name":"Striker","v":12,"h":0,"d":10},  {"name":"Ash","v":10,"h":1,"d":9},
            {"name":"Buck","v":24,"h":0,"d":10},      {"name":"Twitch","v":14,"h":-2,"d":8},
            {"name":"Sledge","v":8,"h":0,"d":10},     {"name":"Thatcher","v":9,"h":0,"d":10},
            {"name":"Thermite","v":12,"h":0,"d":10},  {"name":"Glaz","v":15,"h":0,"d":15},
            {"name":"Fuze","v":14,"h":1,"d":10},      {"name":"Blitz","v":6,"h":0,"d":10},
            {"name":"IQ","v":11,"h":1,"d":10},        {"name":"Blackbeard","v":13,"h":0,"d":10},
            {"name":"Capitão","v":10,"h":0,"d":10},   {"name":"Hibana","v":14,"h":-2,"d":9},
            {"name":"Jackal","v":12,"h":-1,"d":10},   {"name":"Ying","v":11,"h":1,"d":10},
            {"name":"Zofia","v":15,"h":2,"d":10},     {"name":"Dokkaebi","v":30,"h":-2,"d":7},
            {"name":"Lion","v":12,"h":0,"d":10},      {"name":"Finka","v":10,"h":0,"d":10},
            {"name":"Maverick","v":13,"h":1,"d":10},  {"name":"Nomad","v":12,"h":0,"d":10},
            {"name":"Gridlock","v":14,"h":0,"d":10},  {"name":"Nøkk","v":9,"h":0,"d":10},
            {"name":"Amaru","v":14,"h":2,"d":10},     {"name":"Kali","v":40,"h":0,"d":20},
            {"name":"Iana","v":11,"h":0,"d":10},      {"name":"Ace","v":12,"h":-1,"d":10},
            {"name":"Zero","v":13,"h":1,"d":10},      {"name":"Flores","v":12,"h":0,"d":10},
            {"name":"Osa","v":11,"h":0,"d":10},       {"name":"Sens","v":16,"h":3,"d":10},
            {"name":"Grim","v":12,"h":1,"d":10},      {"name":"Brava","v":11,"h":-2,"d":10},
            {"name":"Ram","v":15,"h":0,"d":10},       {"name":"Deimos","v":18,"h":0,"d":12},
        ]

    def _defenders(self):
        return [
            {"name":"Sentry","v":8,"h":0,"d":10},       {"name":"Smoke","v":12,"h":0,"d":10},
            {"name":"Mute","v":9,"h":0,"d":10},          {"name":"Castle","v":8,"h":0,"d":10},
            {"name":"Pulse","v":8,"h":0,"d":10},         {"name":"Doc","v":10,"h":0,"d":10},
            {"name":"Rook","v":10,"h":0,"d":10},         {"name":"Kapkan","v":11,"h":0,"d":10},
            {"name":"Tachanka","v":12,"h":0,"d":10},     {"name":"Jäger","v":12,"h":1,"d":10},
            {"name":"Bandit","v":13,"h":-1,"d":10},      {"name":"Frost","v":7,"h":0,"d":10},
            {"name":"Valkyrie","v":9,"h":0,"d":10},      {"name":"Caveira","v":11,"h":0,"d":10},
            {"name":"Echo","v":10,"h":0,"d":10},         {"name":"Mira","v":14,"h":-2,"d":10},
            {"name":"Lesion","v":9,"h":0,"d":10},        {"name":"Ela","v":18,"h":4,"d":9},
            {"name":"Vigil","v":10,"h":0,"d":10},        {"name":"Maestro","v":13,"h":1,"d":10},
            {"name":"Alibi","v":11,"h":0,"d":10},        {"name":"Kaid","v":14,"h":0,"d":10},
            {"name":"Mozzie","v":10,"h":0,"d":10},       {"name":"Warden","v":9,"h":0,"d":10},
            {"name":"Goyo","v":12,"h":0,"d":10},         {"name":"Wamai","v":11,"h":0,"d":10},
            {"name":"Oryx","v":10,"h":0,"d":10},         {"name":"Melusi","v":9,"h":0,"d":10},
            {"name":"Aruni","v":13,"h":0,"d":10},        {"name":"Thunderbird","v":12,"h":1,"d":10},
            {"name":"Thorn","v":11,"h":0,"d":10},        {"name":"Azami","v":10,"h":0,"d":10},
            {"name":"Solis","v":9,"h":0,"d":10},         {"name":"Fenrir","v":10,"h":0,"d":10},
            {"name":"Tubarão","v":14,"h":0,"d":10},
        ]


# ══════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════
if __name__ == "__main__":
    try:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        root = ctk.CTk()
        VoidMacro(root)
        root.mainloop()
    except Exception:
        err = traceback.format_exc()
        log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "void_crash.log")
        with open(log_path, "w") as f:
            f.write(err)
        ctypes.windll.user32.MessageBoxW(0, f"VOID crashed:\n\n{err}", "VOID ERROR", 0x10)
