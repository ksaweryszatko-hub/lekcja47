import calendar
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from tkinter import BooleanVar, messagebox, simpledialog, ttk

import customtkinter as ctk


class Database:
    def __init__(self, database_path=None):
        if database_path is None:
            database_path = Path(__file__).with_name("tasks.db")

        self.connection = sqlite3.connect(database_path)
        self.connection.execute("PRAGMA foreign_keys = ON")
        self._create_tables()

    def _create_tables(self):
        with self.connection:
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Do zrobienia',
                    due_date TEXT
                )
                """
            )
            task_columns = {
                row[1] for row in self.connection.execute("PRAGMA table_info(tasks)")
            }
            if "due_date" not in task_columns:
                self.connection.execute("ALTER TABLE tasks ADD COLUMN due_date TEXT")
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS habits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL
                )
                """
            )
            self.connection.execute(
                """
                CREATE TABLE IF NOT EXISTS habit_entries (
                    habit_id INTEGER NOT NULL,
                    completed_on TEXT NOT NULL,
                    completed INTEGER NOT NULL CHECK (completed IN (0, 1)),
                    PRIMARY KEY (habit_id, completed_on),
                    FOREIGN KEY (habit_id) REFERENCES habits(id) ON DELETE CASCADE
                )
                """
            )

    def add_task(self, title, due_date=None):
        with self.connection:
            self.connection.execute(
                "INSERT INTO tasks (title, due_date) VALUES (?, ?)",
                (title, due_date),
            )

    def get_tasks(self):
        return self.connection.execute(
            "SELECT id, title, status, due_date FROM tasks ORDER BY id"
        ).fetchall()

    def update_task_status(self, task_id, status):
        with self.connection:
            self.connection.execute(
                "UPDATE tasks SET status = ? WHERE id = ?",
                (status, task_id),
            )

    def delete_task(self, task_id):
        with self.connection:
            self.connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))

    def add_habit(self, name):
        with self.connection:
            self.connection.execute("INSERT INTO habits (name) VALUES (?)", (name,))

    def get_habits_for_date(self, completed_on):
        return self.connection.execute(
            """
            SELECT habits.id, habits.name, COALESCE(habit_entries.completed, 0)
            FROM habits
            LEFT JOIN habit_entries
                ON habit_entries.habit_id = habits.id
                AND habit_entries.completed_on = ?
            ORDER BY habits.id
            """,
            (completed_on,),
        ).fetchall()

    def get_habit_completion_dates(self, habit_id):
        return self.connection.execute(
            """
            SELECT completed_on
            FROM habit_entries
            WHERE habit_id = ? AND completed = 1
            ORDER BY completed_on
            """,
            (habit_id,),
        ).fetchall()

    def set_habit_completion(self, habit_id, completed_on, completed):
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO habit_entries (habit_id, completed_on, completed)
                VALUES (?, ?, ?)
                ON CONFLICT (habit_id, completed_on)
                DO UPDATE SET completed = excluded.completed
                """,
                (habit_id, completed_on, int(completed)),
            )

    def update_habit_name(self, habit_id, name):
        with self.connection:
            self.connection.execute(
                "UPDATE habits SET name = ? WHERE id = ?",
                (name, habit_id),
            )

    def delete_habit(self, habit_id):
        with self.connection:
            self.connection.execute("DELETE FROM habits WHERE id = ?", (habit_id,))

    def close(self):
        self.connection.close()


class DatePicker(ctk.CTkToplevel):
    MONTHS = (
        "Styczeń",
        "Luty",
        "Marzec",
        "Kwiecień",
        "Maj",
        "Czerwiec",
        "Lipiec",
        "Sierpień",
        "Wrzesień",
        "Październik",
        "Listopad",
        "Grudzień",
    )
    WEEKDAYS = ("Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd")

    def __init__(self, master, selected_date, on_select):
        super().__init__(master)
        self.title("Wybierz termin")
        self.geometry("360x390")
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())
        self.grab_set()

        self.selected_date = selected_date
        self.on_select = on_select
        self.displayed_year = selected_date.year
        self.displayed_month = selected_date.month

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=16, pady=16)

        navigation = ctk.CTkFrame(content, fg_color="transparent")
        navigation.pack(fill="x", pady=(0, 12))
        navigation.grid_columnconfigure(1, weight=1)

        previous_button = ctk.CTkButton(
            navigation,
            text="<",
            width=44,
            height=40,
            command=lambda: self._change_month(-1),
        )
        previous_button.grid(row=0, column=0, padx=(0, 8))

        self.month_label = ctk.CTkLabel(
            navigation,
            text="",
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        self.month_label.grid(row=0, column=1)

        next_button = ctk.CTkButton(
            navigation,
            text=">",
            width=44,
            height=40,
            command=lambda: self._change_month(1),
        )
        next_button.grid(row=0, column=2, padx=(8, 0))

        weekdays_frame = ctk.CTkFrame(content, fg_color="transparent")
        weekdays_frame.pack(fill="x")
        self.days_frame = ctk.CTkFrame(content, fg_color="transparent")
        self.days_frame.pack(fill="both", expand=True, pady=(4, 0))

        for column, weekday in enumerate(self.WEEKDAYS):
            weekdays_frame.grid_columnconfigure(column, weight=1)
            self.days_frame.grid_columnconfigure(column, weight=1)
            weekday_label = ctk.CTkLabel(
                weekdays_frame,
                text=weekday,
                font=ctk.CTkFont(size=13, weight="bold"),
            )
            weekday_label.grid(row=0, column=column, pady=4)

        self._render_calendar()

    def _change_month(self, offset):
        self.displayed_month += offset
        if self.displayed_month < 1:
            self.displayed_month = 12
            self.displayed_year -= 1
        elif self.displayed_month > 12:
            self.displayed_month = 1
            self.displayed_year += 1
        self._render_calendar()

    def _render_calendar(self):
        self.month_label.configure(
            text=f"{self.MONTHS[self.displayed_month - 1]} {self.displayed_year}"
        )
        for child in self.days_frame.winfo_children():
            child.destroy()

        month_weeks = calendar.Calendar(
            firstweekday=calendar.MONDAY
        ).monthdayscalendar(self.displayed_year, self.displayed_month)
        for row, week in enumerate(month_weeks):
            for column, day in enumerate(week):
                if day == 0:
                    continue
                day_button = ctk.CTkButton(
                    self.days_frame,
                    text=str(day),
                    width=38,
                    height=36,
                    command=lambda selected_day=day: self._select_day(selected_day),
                )
                day_button.grid(
                    row=row,
                    column=column,
                    sticky="nsew",
                    padx=2,
                    pady=2,
                )

    def _select_day(self, day):
        selected_date = date(self.displayed_year, self.displayed_month, day)
        self.on_select(selected_date.isoformat())
        self.destroy()


class TasksTab(ctk.CTkFrame):
    STATUSES = ("Do zrobienia", "W trakcie", "Zrobione")
    STATUS_COLORS = {
        "Do zrobienia": (
            ("#EFF6FF", "#182A46"),
            ("#DBEAFE", "#223B62"),
            ("#1D4ED8", "#93C5FD"),
        ),
        "W trakcie": (
            ("#FFFBEB", "#3B2E16"),
            ("#FEF3C7", "#59421C"),
            ("#B45309", "#FCD34D"),
        ),
        "Zrobione": (
            ("#ECFDF5", "#163A2B"),
            ("#D1FAE5", "#1D4A36"),
            ("#047857", "#6EE7B7"),
        ),
    }

    def __init__(self, master, database):
        super().__init__(master)
        self.database = database
        self.task_lists = {}

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        input_frame = ctk.CTkFrame(self, fg_color="transparent")
        input_frame.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 4))
        input_frame.grid_columnconfigure(0, weight=1)

        self.task_entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="Nazwa zadania",
            height=58,
            font=ctk.CTkFont(size=18),
        )
        self.task_entry.grid(row=0, column=0, sticky="ew", padx=(0, 12))

        self.due_date_entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="Termin (opcjonalnie)",
            width=210,
            height=58,
            font=ctk.CTkFont(size=16),
        )
        self.due_date_entry.grid(row=0, column=1, padx=(0, 12))

        date_button = ctk.CTkButton(
            input_frame,
            text="Wybierz datę",
            command=self._open_date_picker,
            width=150,
            height=58,
            font=ctk.CTkFont(size=16),
        )
        date_button.grid(row=0, column=2, padx=(0, 12))

        add_button = ctk.CTkButton(
            input_frame,
            text="Dodaj zadanie",
            command=self._add_task,
            width=240,
            height=58,
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        add_button.grid(row=0, column=3)

        self.feedback_label = ctk.CTkLabel(self, text="", anchor="w")
        self.feedback_label.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=24,
            pady=(0, 4),
        )

        columns_frame = ctk.CTkFrame(self, fg_color="transparent")
        columns_frame.grid(row=2, column=0, sticky="nsew", padx=12, pady=(4, 16))
        columns_frame.grid_rowconfigure(0, weight=1)
        for column, status in enumerate(self.STATUSES):
            columns_frame.grid_columnconfigure(column, weight=1, uniform="task_column")
            panel_color, _, accent_color = self.STATUS_COLORS[status]
            column_frame = ctk.CTkFrame(columns_frame, fg_color=panel_color)
            column_frame.grid(
                row=0,
                column=column,
                sticky="nsew",
                padx=8,
                pady=4,
            )
            column_frame.grid_rowconfigure(1, weight=1)
            column_frame.grid_columnconfigure(0, weight=1)

            heading = ctk.CTkLabel(
                column_frame,
                text=status,
                font=ctk.CTkFont(size=18, weight="bold"),
                text_color=accent_color,
            )
            heading.grid(row=0, column=0, padx=12, pady=12)

            task_list = ctk.CTkScrollableFrame(column_frame, fg_color=panel_color)
            task_list.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
            self.task_lists[status] = task_list

        self._load_tasks()

    def _open_date_picker(self):
        current_date = self.due_date_entry.get().strip()
        try:
            selected_date = date.fromisoformat(current_date)
        except ValueError:
            selected_date = date.today()

        DatePicker(self, selected_date, self._set_due_date)

    def _set_due_date(self, selected_date):
        self.due_date_entry.delete(0, "end")
        self.due_date_entry.insert(0, selected_date)
        self.feedback_label.configure(text="")

    def _move_task(self, task_id, current_status, direction):
        status_index = self.STATUSES.index(current_status)
        next_index = status_index + direction
        if 0 <= next_index < len(self.STATUSES):
            self.database.update_task_status(task_id, self.STATUSES[next_index])
            self._load_tasks()

    def _delete_task(self, task_id, title):
        confirmed = messagebox.askyesno(
            "Potwierdź usunięcie",
            f"Czy na pewno usunąć zadanie „{title}”?",
            icon="warning",
            parent=self.winfo_toplevel(),
        )
        if confirmed:
            self.database.delete_task(task_id)
            self._load_tasks()

    def _add_task(self):
        title = self.task_entry.get().strip()
        if not title:
            self.feedback_label.configure(text="Wpisz nazwę zadania.")
            return

        due_date_text = self.due_date_entry.get().strip()
        if due_date_text:
            try:
                due_date = date.fromisoformat(due_date_text).isoformat()
            except ValueError:
                self.feedback_label.configure(
                    text="Podaj poprawny termin w formacie RRRR-MM-DD."
                )
                return
        else:
            due_date = None

        self.database.add_task(title, due_date)
        self.task_entry.delete(0, "end")
        self.due_date_entry.delete(0, "end")
        self.feedback_label.configure(text="")
        self._load_tasks()

    def _load_tasks(self):
        for task_list in self.task_lists.values():
            for task_widget in task_list.winfo_children():
                task_widget.destroy()

        for task_id, title, status, due_date in self.database.get_tasks():
            task_list = self.task_lists[status]
            status_index = self.STATUSES.index(status)
            _, card_color, _ = self.STATUS_COLORS[status]
            task_card = ctk.CTkFrame(task_list, fg_color=card_color)
            task_card.pack(fill="x", padx=4, pady=4)
            task_label = ctk.CTkLabel(
                task_card,
                text=title,
                anchor="w",
                justify="left",
                wraplength=280,
            )
            task_label.pack(fill="x", padx=12, pady=10)
            date_label = ctk.CTkLabel(
                task_card,
                text=f"Termin: {due_date}" if due_date else "Bez terminu",
                anchor="w",
                font=ctk.CTkFont(size=13),
            )
            date_label.pack(fill="x", padx=12, pady=(0, 10))

            actions = ctk.CTkFrame(task_card, fg_color="transparent")
            actions.pack(fill="x", padx=8, pady=(0, 8))
            actions.grid_columnconfigure(1, weight=1)

            left_button = ctk.CTkButton(
                actions,
                text="←",
                width=44,
                height=38,
                font=ctk.CTkFont(size=20, weight="bold"),
                state="disabled" if status_index == 0 else "normal",
                fg_color=("#E5E7EB", "#374151") if status_index == 0 else None,
                text_color_disabled=("#6B7280", "#9CA3AF"),
                command=lambda task_id=task_id, status=status: self._move_task(
                    task_id, status, -1
                ),
            )
            left_button.grid(row=0, column=0, sticky="w", padx=(0, 6))

            right_button = ctk.CTkButton(
                actions,
                text="→",
                width=44,
                height=38,
                font=ctk.CTkFont(size=20, weight="bold"),
                state="disabled"
                if status_index == len(self.STATUSES) - 1
                else "normal",
                fg_color=("#E5E7EB", "#374151")
                if status_index == len(self.STATUSES) - 1
                else None,
                text_color_disabled=("#6B7280", "#9CA3AF"),
                command=lambda task_id=task_id, status=status: self._move_task(
                    task_id, status, 1
                ),
            )
            right_button.grid(row=0, column=1, sticky="e", padx=6)

            delete_button = ctk.CTkButton(
                actions,
                text="X",
                width=44,
                height=38,
                fg_color=("#DC2626", "#B91C1C"),
                hover_color=("#B91C1C", "#991B1B"),
                font=ctk.CTkFont(size=16, weight="bold"),
                command=lambda task_id=task_id, title=title: self._delete_task(
                    task_id, title
                ),
            )
            delete_button.grid(row=0, column=2, sticky="e", padx=(6, 0))


class HabitsTab(ctk.CTkFrame):
    def __init__(self, master, database):
        super().__init__(master)
        self.database = database

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=2)
        self.grid_rowconfigure(3, weight=1)

        input_frame = ctk.CTkFrame(self, fg_color="transparent")
        input_frame.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 4))
        input_frame.grid_columnconfigure(0, weight=1)

        self.habit_entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="Nazwa nawyku",
            height=52,
            font=ctk.CTkFont(size=18),
        )
        self.habit_entry.grid(row=0, column=0, sticky="ew", padx=(0, 12))

        add_button = ctk.CTkButton(
            input_frame,
            text="Dodaj nawyk",
            command=self._add_habit,
            width=200,
            height=52,
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        add_button.grid(row=0, column=1)

        self.feedback_label = ctk.CTkLabel(self, text="", anchor="w")
        self.feedback_label.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=24,
            pady=(0, 4),
        )

        habits_section = ctk.CTkFrame(self)
        habits_section.grid(row=2, column=0, sticky="nsew", padx=16, pady=8)
        habits_section.grid_columnconfigure(0, weight=1)
        habits_section.grid_rowconfigure(1, weight=1)

        habits_heading = ctk.CTkLabel(
            habits_section,
            text="Nawyki na dziś",
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        habits_heading.grid(row=0, column=0, sticky="w", padx=12, pady=8)

        self.habits_list = ctk.CTkScrollableFrame(habits_section)
        self.habits_list.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))

        chart_section = ctk.CTkFrame(self)
        chart_section.grid(row=3, column=0, sticky="nsew", padx=16, pady=(4, 16))
        chart_section.grid_columnconfigure(0, weight=1)
        chart_section.grid_rowconfigure(1, weight=1)

        chart_heading = ctk.CTkLabel(
            chart_section,
            text="Passa nawyków (dni)",
            font=ctk.CTkFont(size=18, weight="bold"),
        )
        chart_heading.grid(row=0, column=0, sticky="w", padx=12, pady=8)

        self.chart_rows = ctk.CTkScrollableFrame(chart_section, height=140)
        self.chart_rows.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))

        self._refresh_view()

    @staticmethod
    def _calculate_streak(completion_dates, today):
        completed_dates = {date.fromisoformat(row[0]) for row in completion_dates}
        if today in completed_dates:
            streak_date = today
        elif today - timedelta(days=1) in completed_dates:
            streak_date = today - timedelta(days=1)
        else:
            return 0

        streak = 0
        while streak_date in completed_dates:
            streak += 1
            streak_date -= timedelta(days=1)
        return streak

    def _add_habit(self):
        name = self.habit_entry.get().strip()
        if not name:
            self.feedback_label.configure(text="Wpisz nazwę nawyku.")
            return

        self.database.add_habit(name)
        self.habit_entry.delete(0, "end")
        self.feedback_label.configure(text="")
        self._refresh_view()

    def _toggle_habit(self, habit_id, variable):
        self.database.set_habit_completion(
            habit_id,
            date.today().isoformat(),
            variable.get(),
        )
        self._refresh_view()

    def _edit_habit(self, habit_id, name):
        new_name = simpledialog.askstring(
            "Edytuj nawyk",
            "Nazwa nawyku:",
            initialvalue=name,
            parent=self.winfo_toplevel(),
        )
        if new_name is None:
            return
        new_name = new_name.strip()
        if not new_name:
            self.feedback_label.configure(text="Nazwa nawyku nie może być pusta.")
            return

        self.database.update_habit_name(habit_id, new_name)
        self.feedback_label.configure(text="")
        self._refresh_view()

    def _delete_habit(self, habit_id, name):
        confirmed = messagebox.askyesno(
            "Potwierdź usunięcie",
            f"Czy na pewno usunąć nawyk „{name}”?",
            icon="warning",
            parent=self.winfo_toplevel(),
        )
        if confirmed:
            self.database.delete_habit(habit_id)
            self._refresh_view()

    def _refresh_view(self):
        for widget in self.habits_list.winfo_children():
            widget.destroy()
        for widget in self.chart_rows.winfo_children():
            widget.destroy()

        today = date.today()
        habits = self.database.get_habits_for_date(today.isoformat())
        streaks = []

        for habit_id, name, completed in habits:
            completion_dates = self.database.get_habit_completion_dates(habit_id)
            streak = self._calculate_streak(completion_dates, today)
            streaks.append((name, streak))

            row = ctk.CTkFrame(self.habits_list)
            row.pack(fill="x", padx=4, pady=4)
            row.grid_columnconfigure(0, weight=1)

            variable = BooleanVar(master=self, value=bool(completed))
            checkbutton = ttk.Checkbutton(
                row,
                text=name,
                variable=variable,
                command=lambda habit_id=habit_id, variable=variable: self._toggle_habit(
                    habit_id, variable
                ),
            )
            checkbutton.grid(row=0, column=0, sticky="w", padx=12, pady=10)

            streak_label = ctk.CTkLabel(
                row,
                text=f"Passa: {streak} dni",
                font=ctk.CTkFont(size=14, weight="bold"),
            )
            streak_label.grid(row=0, column=1, padx=12)

            edit_button = ctk.CTkButton(
                row,
                text="Edytuj",
                width=90,
                height=36,
                command=lambda habit_id=habit_id, name=name: self._edit_habit(
                    habit_id, name
                ),
            )
            edit_button.grid(row=0, column=2, padx=4)

            delete_button = ctk.CTkButton(
                row,
                text="Usuń",
                width=80,
                height=36,
                fg_color=("#DC2626", "#B91C1C"),
                hover_color=("#B91C1C", "#991B1B"),
                command=lambda habit_id=habit_id, name=name: self._delete_habit(
                    habit_id, name
                ),
            )
            delete_button.grid(row=0, column=3, padx=(4, 8))

        maximum_streak = max((streak for _, streak in streaks), default=0)
        for name, streak in streaks:
            chart_row = ctk.CTkFrame(self.chart_rows, fg_color="transparent")
            chart_row.pack(fill="x", padx=4, pady=5)
            chart_row.grid_columnconfigure(1, weight=1)

            name_label = ctk.CTkLabel(
                chart_row,
                text=name,
                anchor="w",
                width=180,
            )
            name_label.grid(row=0, column=0, sticky="w", padx=(4, 12))

            bar = ctk.CTkProgressBar(chart_row, height=16)
            bar.grid(row=0, column=1, sticky="ew", padx=8)
            bar.set(streak / maximum_streak if maximum_streak else 0)

            days_label = ctk.CTkLabel(
                chart_row,
                text=f"{streak} dni",
                width=70,
                anchor="e",
            )
            days_label.grid(row=0, column=2, sticky="e", padx=8)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Aplikacja do zarzadzania zadaniami")
        self.geometry("1200x800")
        self.database = Database()

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.tasks_tab = TasksTab(self.notebook, self.database)
        self.habits_tab = HabitsTab(self.notebook, self.database)
        self.notebook.add(self.tasks_tab, text="Zadania")
        self.notebook.add(self.habits_tab, text="Nawyki")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self):
        self.database.close()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
