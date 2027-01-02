"""Tööotsingu abilise eestikeelne töölauavaade."""

import re
import tkinter as tk
import webbrowser
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
from tkinter import filedialog, messagebox, ttk
from typing import TypeVar

from cv_match import CvViga, Recommendation, normalize, read_cv, recommend_offer
from export_csv import HEADERS, build_table, save_csv
from main import format_salary
from models import JobOffer, summarize
from tootukassa import (
    BASE_URL,
    ToootsinguViga,
    search_many,
    split_keywords,
    fetch_salary_batch,
    iter_rows,
    parse_offer,
)

CANVAS = "#EFF4FB"
PAPER = "#FFFFFF"
INK = "#142443"
MUTED = "#456059"
GREEN = "#1557B0"
MINT = "#B6E9FF"
LINE = "#CFDCD3"
ERROR = "#9C372C"
FONT = "Segoe UI"
RESULT = TypeVar("RESULT")


def cv_suggestion(path: Path, progress: Callable[[str], None]) -> Recommendation | None:
    """Võrdle CV-d kohapeal ja lisa soovitatud pakkumisele avalik palgainfo."""
    text = read_cv(path)
    progress("Võrdlen CV ameteid ja oskusi Töötukassa pakkumistega …")
    offers = (parse_offer(row) for row in iter_rows(""))
    match = recommend_offer(text, offers)
    if match is None:
        return None
    salary = fetch_salary_batch([match.offer.id]).get(match.offer.id)
    return replace(match, offer=replace(match.offer, salary=salary))


def search_jobs(keyword: str, progress: Callable[[str], None]) -> list[JobOffer]:
    """Säilita kõik otsingutulemused ja tõsta ametinimetuse vasted ettepoole."""
    terms = [normalize(t) for t in split_keywords(keyword)]

    def title_priority(offer: JobOffer) -> int:
        title = normalize(offer.title)
        if title in terms:
            return 0
        return 1 if any(f" {t} " in f" {title} " for t in terms) else 2

    return sorted(search_many(keyword, progress=progress), key=title_priority)


def is_offer_url(url: str) -> bool:
    """Kontrolli, et kandideerimisnupp avaks Töötukassa kuulutuse."""
    return bool(
        re.fullmatch(rf"{re.escape(BASE_URL)}/et/toopakkumised/[a-zA-Z0-9-]+", url)
    )


class JobSearchApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.busy = False
        self.controls: list[ttk.Widget] = []
        self.keyword = tk.StringVar()
        root.title("Tööotsingu abiline")
        root.geometry("1080x680")
        root.minsize(860, 600)
        root.configure(background=CANVAS)
        self.configure_styles()

        header = tk.Frame(root, background=INK, padx=30, pady=13)
        header.pack(fill="x")
        self.button(header, "Kasutusjuhend", self.show_help).pack(side="right")
        tk.Frame(root, bg="#38BFC8", height=4).pack(fill="x")
        self.label(
            header, "Tööotsingu abiline", size=25, bold=True, foreground=PAPER, bg=INK
        ).pack(anchor="w")
        self.label(
            header,
            "Leia Töötukassa pakkumisi CV või ameti järgi.",
            foreground=MINT,
            bg=INK,
        ).pack(anchor="w", pady=(4, 0))

        body = tk.Frame(root, background=CANVAS, padx=28, pady=13)
        body.pack(fill="both", expand=True)
        self.form = self.panel(body)
        self.form.pack(fill="x")
        self.status_row = tk.Frame(body, background=CANVAS)
        self.progress = ttk.Progressbar(
            self.status_row,
            mode="indeterminate",
            length=95,
            style="Jobs.Horizontal.TProgressbar",
        )
        self.status = self.label(self.status_row, "", foreground=MUTED, bg=CANVAS)
        self.status.pack(side="left", fill="x", pady=4)
        self.content = tk.Frame(body, background=CANVAS)
        self.content.pack(fill="both", expand=True, pady=(14, 0))
        self.show_search()

    @staticmethod
    def label(
        parent: tk.Misc,
        text: str,
        *,
        size: int = 11,
        bold: bool = False,
        foreground: str = INK,
        bg: str = PAPER,
    ) -> tk.Label:
        return tk.Label(
            parent,
            text=text,
            background=bg,
            foreground=foreground,
            font=(FONT, size, "bold" if bold else "normal"),
            anchor="w",
            justify="left",
        )

    @staticmethod
    def panel(parent: tk.Misc) -> tk.Frame:
        return tk.Frame(
            parent,
            background=PAPER,
            highlightbackground=LINE,
            highlightthickness=1,
            padx=18,
            pady=14,
        )

    def configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            "Primary.TButton",
            font=(FONT, 10, "bold"),
            padding=(14, 8),
            foreground=PAPER,
            background=GREEN,
            bordercolor=GREEN,
            lightcolor=GREEN,
            darkcolor=GREEN,
            focusthickness=2,
            focuscolor=MINT,
        )
        style.map(
            "Primary.TButton",
            background=[("disabled", LINE), ("pressed", INK), ("active", "#143F91")],
            foreground=[("disabled", MUTED)],
        )
        style.configure(
            "Secondary.TButton",
            font=(FONT, 10),
            padding=(12, 8),
            foreground=INK,
            background=PAPER,
            bordercolor=LINE,
            lightcolor=PAPER,
            darkcolor=PAPER,
            focusthickness=2,
            focuscolor=GREEN,
        )
        style.map("Secondary.TButton", background=[("active", CANVAS)])
        style.configure(
            "Jobs.TEntry",
            padding=8,
            fieldbackground=PAPER,
            foreground=INK,
            bordercolor=LINE,
        )
        style.map("Jobs.TEntry", bordercolor=[("focus", GREEN)])
        style.configure(
            "Jobs.Treeview",
            background=PAPER,
            fieldbackground=PAPER,
            foreground=INK,
            rowheight=32,
            font=(FONT, 10),
            bordercolor=LINE,
        )
        style.configure(
            "Jobs.Treeview.Heading",
            background=CANVAS,
            foreground=INK,
            font=(FONT, 10, "bold"),
            padding=(8, 7),
            bordercolor=LINE,
        )
        style.map(
            "Jobs.Treeview",
            background=[("selected", MINT)],
            foreground=[("selected", INK)],
        )
        style.configure(
            "Jobs.Horizontal.TProgressbar", background=GREEN, troughcolor=LINE
        )

    @staticmethod
    def clear(frame: tk.Frame) -> None:
        for widget in frame.winfo_children():
            widget.destroy()

    def reset_view(self) -> None:
        self.clear(self.form)
        self.clear(self.content)
        self.controls = []
        self.set_status("")

    def set_status(self, message: str, *, error: bool = False) -> None:
        self.status.configure(text=message, foreground=ERROR if error else MUTED)
        if message:
            self.status_row.pack(fill="x", pady=(8, 0), before=self.content)
        else:
            self.status_row.pack_forget()

    def button(
        self,
        parent: tk.Misc,
        text: str,
        action: Callable[[], None],
        *,
        primary: bool = False,
    ) -> ttk.Button:
        return ttk.Button(
            parent,
            text=text,
            command=action,
            style="Primary.TButton" if primary else "Secondary.TButton",
        )

    def show_help(self) -> None:
        """Ava juhend ka otsingu tulemusi kaotamata."""
        messagebox.showinfo(
            "Kasutusjuhend",
            "1. Sisesta näiteks müüja, koka abi ja vajuta Enter. "
            "Koma alustab uut otsingut. Tühik hoiab fraasi koos.\n\n"
            "2. Vali tabelist rida. Topeltklõps või Enter avab kuulutuse "
            "brauseris. Kandideerimiseks järgi kuulutuse juhiseid.\n\n"
            "3. Salvesta CSV kirjutab kõik tabeli read koos linkidega faili. "
            "Excelis vali vajadusel eraldajaks semikoolon.\n\n"
            "4. Vali CV annab ühe soovituse tekstiga PDF-i või DOCX-i põhjal. "
            "CV jääb sinu arvutisse.",
            parent=self.root,
        )

    def export_results(self, table: list[list[str]]) -> None:
        """Küsi failinime ja teata kirjutamise tulemusest."""
        name = filedialog.asksaveasfilename(
            parent=self.root, title="Salvesta tööpakkumised",
            initialfile="toopakkumised.csv", defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
        )
        if not name:
            return
        try:
            save_csv(Path(name), table)
        except OSError as error:
            messagebox.showerror("Salvestamine ebaõnnestus", str(error), parent=self.root)
            return
        self.set_status(f"Salvestatud {len(table)} rida faili {Path(name).name}")

    def show_search(self, message: str = "", *, error: bool = False) -> None:
        """Ava ametiotsing ja vii klaviatuurifookus sisestusväljale."""
        self.reset_view()
        self.label(self.form, "Millist tööd otsid?", size=17, bold=True).pack(
            anchor="w"
        )
        self.label(
            self.form, "Eralda otsingud komaga. Näiteks müüja, koka abi, õpetaja",
            foreground=MUTED,
        ).pack(anchor="w")
        fields = tk.Frame(self.form, background=PAPER)
        fields.pack(fill="x", pady=(10, 0))
        entry = ttk.Entry(
            fields, textvariable=self.keyword, style="Jobs.TEntry", font=(FONT, 11)
        )
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda event: self.start_search())
        search = self.button(
            fields, "Otsi Töötukassast", self.start_search, primary=True
        )
        search.pack(side="left", padx=(8, 0))
        choose = self.button(fields, "Vali CV", self.choose_cv)
        choose.pack(side="left", padx=(8, 0))
        self.controls = [entry, search, choose]
        self.set_status(message, error=error)
        entry.focus_set()
        entry.selection_range(0, "end")
        if not message:
            for number, title, hint in (
                ("01", "Otsi ametit", "Sisesta üks või mitu ametit ja vajuta Enter."),
                ("02", "Proovi CV-ga", "Vali tekstiga PDF või DOCX. CV jääb sinu arvutisse."),
                ("03", "Võta tulemused kaasa", "Salvesta otsingutulemused koos linkidega CSV-faili."),
            ):
                card = self.panel(self.content)
                card.pack(fill="x", pady=(0, 7))
                self.label(card, number, size=15, bold=True, foreground=GREEN).pack(
                    side="left", padx=(0, 18)
                )
                self.label(card, title, bold=True).pack(anchor="w")
                self.label(card, hint, foreground=MUTED).pack(anchor="w")

    def start_task(
        self,
        message: str,
        action: Callable[[Callable[[str], None]], RESULT],
        done: Callable[[RESULT], None],
    ) -> None:
        """Tee faili- ja võrgutöö taustal ning uuenda vaadet Tkinteri lõimest."""
        if self.busy:
            return
        self.busy = True
        self.clear(self.content)
        for control in self.controls:
            control.state(["disabled"])
        self.set_status(message)
        self.progress.pack(side="right", padx=(10, 0))
        self.progress.start(12)
        # Taustalõim edastab töö oleku järjekorra kaudu, vidinaid muudab põhilõim.
        events = SimpleQueue()

        def work() -> None:
            try:
                result = action(lambda status: events.put(("status", status)))
                events.put(("done", result))
            except (CvViga, ToootsinguViga) as error:
                events.put(("error", str(error)))
            except Exception:
                events.put(
                    ("error", "Toiming ebaõnnestus. Proovi uuesti või vali teine fail.")
                )

        def poll() -> None:
            while True:
                try:
                    event, value = events.get_nowait()
                except Empty:
                    self.root.after(60, poll)
                    return
                if event == "status":
                    self.set_status(value)
                    continue
                self.busy = False
                for control in self.controls:
                    control.state(["!disabled"])
                self.progress.stop()
                self.progress.pack_forget()
                if event == "error":
                    self.set_status(value, error=True)
                else:
                    self.set_status("")
                    done(value)
                return

        Thread(target=work, daemon=True).start()
        self.root.after(60, poll)

    def choose_cv(self) -> None:
        """Lase kasutajal valida CV ja käivita valitud faili analüüs."""
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Vali oma CV",
            filetypes=[
                ("CV failid", ("*.pdf", "*.docx")),
                ("PDF", "*.pdf"),
                ("Word", "*.docx"),
            ],
        )
        if path:
            self.start_task(
                "Loen CV-d …",
                lambda progress: cv_suggestion(Path(path), progress),
                self.show_suggestion,
            )

    def show_suggestion(self, match: Recommendation | None) -> None:
        """Kuva CV põhjal leitud soovitus või suuna kasutaja ametiotsingusse."""
        if match is None:
            self.show_search(
                "CV põhjal sobivat pakkumist ei leitud. Proovi otsida ameti järgi."
            )
            return
        self.reset_view()
        self.label(self.form, "Soovitus sinu CV põhjal", size=17, bold=True).pack(
            anchor="w"
        )
        self.label(self.form, match.reason, foreground=MUTED).pack(
            anchor="w", pady=(4, 0)
        )
        card = self.panel(self.content)
        card.pack(fill="x")
        self.label(card, match.offer.title, size=20, bold=True).pack(anchor="w")
        self.label(
            card, match.offer.employer or "Tööandja märkimata", foreground=MUTED
        ).pack(anchor="w", pady=(4, 12))
        actions = tk.Frame(card, background=PAPER)
        actions.pack(fill="x")
        accept = self.button(
            actions, "Sobib", lambda: self.show_accepted(match.offer), primary=True
        )
        accept.pack(side="left")
        self.button(actions, "Ei sobi", self.show_search).pack(side="left", padx=(8, 0))
        accept.focus_set()

    def start_search(self) -> None:
        """Kontrolli märksõna ja käivita Töötukassa otsing."""
        keyword = self.keyword.get().strip()
        if not normalize(keyword):
            self.set_status("Sisesta ametinimetus, näiteks keevitaja.", error=True)
            return
        self.start_task(
            "Laen Töötukassa pakkumisi …",
            lambda progress: search_jobs(keyword, progress),
            self.show_results,
        )

    def open_offer(self, offer: JobOffer) -> None:
        """Ava valitud pakkumise link kasutaja brauseris."""
        if not is_offer_url(offer.url):
            self.set_status("Kuulutuse link pole Töötukassa aadress.", error=True)
            return
        try:
            opened = webbrowser.open(offer.url, new=2)
        except (OSError, webbrowser.Error):
            opened = False
        if not opened:
            self.set_status("Kuulutuse avamine brauseris ebaõnnestus.", error=True)

    def show_accepted(self, offer: JobOffer) -> None:
        self.reset_view()
        self.label(self.form, "Valitud pakkumine", size=17, bold=True).pack(side="left")
        self.button(self.form, "Otsi uut ametit", self.show_search).pack(side="right")
        card = self.panel(self.content)
        card.pack(fill="x")
        self.offer_details(card, offer).focus_set()

    def show_results(self, offers: list[JobOffer]) -> None:
        """Näita keritavat tulemuste tabelit ja valitud pakkumise andmeid."""
        self.clear(self.content)
        if not offers:
            self.set_status(
                "Sellele ametile pakkumisi ei leitud. Proovi teist märksõna."
            )
            return

        self.set_status("")
        info = tk.Frame(self.content, background=CANVAS)
        info.pack(fill="x", pady=(0, 7))
        count = "pakkumine" if len(offers) == 1 else "pakkumist"
        self.label(info, f"{len(offers)} {count}", size=14, bold=True, bg=CANVAS).pack(
            side="left"
        )
        table = build_table(offers)
        self.button(
            info, "Salvesta CSV", lambda: self.export_results(table), primary=True
        ).pack(side="right", padx=(12, 0))
        stats = summarize(offers)
        self.label(
            info, f"Palgasummaga {stats.with_salary}", foreground=MUTED, bg=CANVAS
        ).pack(side="right")

        # Jäta kandideerimisnupule ruum enne keritava loendi paigutamist.
        detail = self.panel(self.content)
        detail.pack(side="bottom", fill="x", pady=(10, 0))
        listing = tk.Frame(self.content, background=CANVAS)
        listing.pack(fill="both", expand=True)
        tree = ttk.Treeview(
            listing,
            columns=("title", "company", "location", "salary"),
            show="headings",
            selectmode="browse",
            style="Jobs.Treeview",
            height=5,
        )
        scrollbar = ttk.Scrollbar(listing, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        for column, title, width in zip(tree["columns"], HEADERS[:4], (245, 180, 190, 145)):
            tree.heading(column, text=title, anchor="w")
            tree.column(column, width=width, minwidth=95, anchor="w")
        tree.tag_configure("stripe", background="#EDF5FF")
        by_id = {}
        # Viies veerg ehk link läheb CSV-sse, ekraanil avab selle nupp.
        for index, (offer, row) in enumerate(zip(offers, table)):
            item = str(offer.id)
            by_id[item] = offer
            tree.insert("", "end", iid=item, values=row[:4],
                        tags=("stripe",) if index % 2 else ())

        def selected_offer() -> JobOffer | None:
            selected = tree.selection()
            return by_id.get(selected[0]) if selected else None

        def update_details(event: tk.Event) -> None:
            offer = selected_offer()
            if offer:
                self.clear(detail)
                self.offer_details(detail, offer)
                self.set_status("")

        def open_selected(event: tk.Event) -> None:
            offer = selected_offer()
            if offer:
                self.open_offer(offer)

        tree.bind("<<TreeviewSelect>>", update_details)
        tree.bind("<Double-1>", lambda event: (
            open_selected(event) if tree.identify_row(event.y) else None
        ))
        tree.bind("<Return>", open_selected)
        first = str(offers[0].id)
        tree.focus(first)
        tree.selection_set(first)
        tree.focus_set()

    def offer_details(self, parent: tk.Frame, offer: JobOffer) -> ttk.Button:
        apply_button = self.button(
            parent,
            "Kandideeri Töötukassas",
            lambda: self.open_offer(offer),
            primary=True,
        )
        apply_button.pack(side="right", padx=(14, 0))
        text_panel = tk.Frame(parent, background=PAPER)
        text_panel.pack(side="left", fill="both", expand=True)
        label = self.label(text_panel, offer.title, size=15, bold=True)
        label.pack(fill="x")
        lines = [
            f"Tööandja: {offer.employer or 'Märkimata'}",
            f"Asukoht: {', '.join(offer.locations) or 'Märkimata'}",
            f"Töötasu: {format_salary(offer.salary)}",
        ]
        if offer.salary and offer.salary.note:
            lines.append(offer.salary.note)
        details = self.label(text_panel, "\n".join(lines), foreground=MUTED)
        details.pack(fill="x", pady=(3, 0))

        def wrap(event: tk.Event) -> None:
            width = max(160, event.width - 4)
            label.configure(wraplength=width)
            details.configure(wraplength=width)

        text_panel.bind("<Configure>", wrap)
        return apply_button


def main() -> None:
    root = tk.Tk()
    JobSearchApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
